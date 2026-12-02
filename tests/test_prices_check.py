"""DESIGN 10 v1.730 (row PRICE1c): `model-routing prices --check` lists stale and undated prices and the routes
a newer price file changes.

The fiction registry `old.json` dates v/a by its file's `as_of`, 2026-10-01, so on 2026-12-31 its price is 91 days
old, over the default 90; v/b states its own `price_as_of`, 2026-11-25, 36 days old; v/c states `null`, no date.
`current.json` lowers v/b from 2.0 and 8.0 USD per 1M input and output tokens to 0.5 and 2.0. Task t1 is measured on
v/a (95/100) and v/b (96/100), both over its 0.8 bar, so at 1000 input and 100 output tokens `cost_effective` picks
v/a at (1000 * 1.0 + 100 * 4.0) / 1e6 = 0.0014 over v/b at 0.0028, and at the current prices v/b at 0.0007; t2 is
measured on v/c alone, so the lower v/b price does not move it; t3 has no measurement and no priors, so `select`
raises `NoModelClearsBar` at both registries and the task is not listed.
"""

import contextlib
import io
import json
from datetime import date
from pathlib import Path

import pytest

from model_routing import DATA_DIR, Registry, Stats
from model_routing.cli import main
from model_routing.router import NoModelClearsBar, Router
from model_routing.tasks import load_tasks

ROOT = Path(__file__).resolve().parents[1]
DAY = "2026-12-31"


def run(argv, today=None):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv, today=today)
    return code, out.getvalue(), err.getvalue()


def write(path, data):
    path.write_text(json.dumps(data), encoding="utf-8")
    return str(path)


def model(model_id, family, price_in, price_out, **extra):
    return dict({"id": model_id, "family": family, "price_in": price_in, "price_out": price_out,
                 "context_window": 100_000}, **extra)


def old_registry(**b_prices):
    b = dict(price_in=2.0, price_out=8.0, **b_prices)
    return {"version": "t", "as_of": "2026-10-01", "currency": "USD",
            "models": [model("v/a", "v", 1.0, 4.0), model("v/b", "w", b["price_in"], b["price_out"], price_as_of="2026-11-25"),
                       model("v/c", "x", 3.0, 12.0, price_as_of=None)]}


def current_registry(b_in=0.5, b_out=2.0, with_c=True):
    rows = [model("v/a", "v", 1.0, 4.0), model("v/b", "w", b_in, b_out)]
    if with_c:
        rows.append(model("v/c", "x", 3.0, 12.0))
    return {"version": "t", "as_of": "2026-12-30", "currency": "USD", "models": rows}


@pytest.fixture
def files(tmp_path):
    task = {"bar": 0.8, "min_samples": 30, "independent_of_generator": False, "expected_input_tokens": 1000,
            "expected_output_tokens": 100}
    stats = Stats()
    stats.add("t1", "v/a", 95, 100)
    stats.add("t1", "v/b", 96, 100)
    stats.add("t2", "v/c", 95, 100)
    stats_path = tmp_path / "stats.json"
    stats.save(stats_path)
    return {"old": write(tmp_path / "old.json", old_registry()),
            "current": write(tmp_path / "current.json", current_registry()),
            "tasks": write(tmp_path / "tasks.json", {"tasks": [dict(task, name=n) for n in ("t1", "t2", "t3")]}),
            "stats": str(stats_path), "priors": str(tmp_path / "no-priors.json"), "dir": tmp_path}


def routes(files, current=None):
    return ["--current", current or files["current"], "--tasks", files["tasks"], "--stats", files["stats"],
            "--priors", files["priors"]]


HEAD = "registry: {path}\ntoday:    2026-12-31\nmax_age:  {days} days\n\n"
# v1.733 (row PRICE1e): the table's fifth column, `price_valid_until`, and the line printed when none is listed
STALE_TABLE = ("model  price_as_of  age_days  price_valid_until  flag\n"
               "-----  -----------  --------  -----------------  -------\n"
               "v/a    2026-10-01   91        -                  stale\n"
               "v/c    -            -         -                  undated\n")
NONE_LINE = "no stale, undated or expired price\n"


# row T67: the model IDs the price table lists, read from its rows alone, the block after the header block (with
# `--current` the task table follows in a block of its own), since the header's first line, `registry: <path>`, holds
# a model ID such as `v/b` whenever a directory of the path ends in `v` and the next one starts with `b`, so a test
# asserts a model is not listed on this list, never on the whole output
def listed(out):
    return [line.split()[0] for line in out.split("\n\n")[1].splitlines()[2:]]


# --- the parser ---------------------------------------------------------------------------------------------

def test_the_help_names_the_command_and_its_options():
    out = io.StringIO()
    with contextlib.redirect_stdout(out), pytest.raises(SystemExit) as stop:
        main(["prices", "--help"])
    assert stop.value.code == 0
    for option in ("--check", "--registry", "--max-age-days", "--today", "--current", "--flavor", "--tasks",
                   "--stats", "--priors"):
        assert option in out.getvalue(), option
    top = io.StringIO()
    with contextlib.redirect_stdout(top), pytest.raises(SystemExit):
        main(["--help"])
    assert "prices" in top.getvalue()


# --- stale and undated prices ------------------------------------------------------------------------------

def test_the_stale_and_the_undated_model_are_listed_in_file_order(files):
    code, out, err = run(["prices", "--check", "--registry", files["old"], "--today", DAY])
    assert (code, err) == (3, "")
    assert out == HEAD.format(path=files["old"], days=90) + STALE_TABLE


def test_a_price_exactly_max_age_days_old_is_not_stale(files):
    code, out, err = run(["prices", "--check", "--registry", files["old"], "--today", DAY, "--max-age-days", "91"])
    assert (code, err) == (3, "")
    assert out == (HEAD.format(path=files["old"], days=91) + "model  price_as_of  age_days  price_valid_until  flag\n"
                   "-----  -----------  --------  -----------------  -------\n"
                   "v/c    -            -         -                  undated\n")
    assert Registry.load(files["old"]).get("v/a").price_age_days(date(2026, 12, 31)) == 91


def test_a_fresh_dated_registry_lists_nothing_and_exits_0(files):
    fresh = write(files["dir"] / "fresh.json", current_registry())
    code, out, err = run(["prices", "--check", "--registry", fresh, "--today", DAY])
    assert (code, err) == (0, "")
    assert out == HEAD.format(path=fresh, days=90) + NONE_LINE


def test_today_comes_from_the_option_then_from_main(files):
    argv = ["prices", "--check", "--registry", files["old"]]
    stated = run(argv + ["--today", DAY])
    assert run(argv, today=date(2026, 12, 31)) == stated
    assert run(argv + ["--today", DAY], today=date(2026, 10, 2)) == stated
    code, out, _ = run(argv, today=date(2026, 12, 30))
    assert "today:    2026-12-30\n" in out and listed(out) == ["v/c"] and code == 3


def test_the_packaged_registry_fresh_on_2026_11_21_and_stale_on_2027_01_28():
    # 2026-11-29 until v1.733 (row PRICE1e), which lists the packaged price that ended on 2026-11-21 from 2026-11-22
    code, out, err = run(["prices", "--check", "--today", "2026-11-21"])
    assert (code, err) == (0, "")
    assert out == "registry: the packaged models.json\ntoday:    2026-11-21\nmax_age:  90 days\n\n" + NONE_LINE
    code, out, err = run(["prices", "--check", "--today", "2027-01-28"])
    assert (code, err) == (3, "")
    rows = out.split("\n\n", 1)[1].splitlines()[2:]
    packaged = Registry.load(DATA_DIR / "models.json").models
    # from v1.773 (row P2c3, 10 v1.773) every model but `openai/gpt-5.6-sol`, read on 2026-12-02 and 57 days old,
    # which is stale from 2027-03-03
    assert [row.split()[0] for row in rows] == [m.id for m in packaged if m.id != "openai/gpt-5.6-sol"]
    assert all(row.split()[1:3] == ["2026-10-29", "91"] and row.split()[-1].startswith("stale") for row in rows)
    code, out, err = run(["prices", "--check", "--today", "2027-03-03"])
    rows = [row.split() for row in out.split("\n\n", 1)[1].splitlines()[2:]]
    assert (code, err) == (3, "") and [row[0] for row in rows] == [m.id for m in packaged]
    assert [row[1:3] for row in rows if row[0] == "openai/gpt-5.6-sol"] == [["2026-12-02", "91"]]


# --- the routes a newer price file changes -----------------------------------------------------------------

def test_the_task_whose_primary_flips_is_listed(files):
    code, out, err = run(["prices", "--check", "--registry", files["old"], "--today", DAY] + routes(files))
    assert (code, err) == (3, "")
    assert out == (HEAD.format(path=files["old"], days=90) + STALE_TABLE + "\n"
                   f"current:  {files['current']}\nflavor:   cost_effective\n\n"
                   "task  primary  current_primary\n"
                   "----  -------  ---------------\n"
                   "t1    v/a      v/b\n")
    tasks, stats = load_tasks(files["tasks"]), Stats.load(files["stats"])
    for path, primary in ((files["old"], "v/a"), (files["current"], "v/b")):
        assert Router(Registry.load(path), tasks, stats, None).select("t1").primary == primary
        assert Router(Registry.load(path), tasks, stats, None).select("t2").primary == "v/c"
        with pytest.raises(NoModelClearsBar):
            Router(Registry.load(path), tasks, stats, None).select("t3")


def test_the_same_prices_change_no_route_and_a_fresh_registry_exits_0(files):
    fresh = write(files["dir"] / "fresh.json", current_registry(b_in=2.0, b_out=8.0))
    same = write(files["dir"] / "same.json", current_registry(b_in=2.0, b_out=8.0))
    code, out, err = run(["prices", "--check", "--registry", fresh, "--today", DAY] + routes(files, same))
    assert (code, err) == (0, "")
    assert out == (HEAD.format(path=fresh, days=90) + NONE_LINE + "\n"
                   f"current:  {same}\nflavor:   cost_effective\n\nno task's primary changes\n")


def test_a_model_the_current_registry_lacks_shows_none(files):
    lacking = write(files["dir"] / "lacking.json", current_registry(b_in=2.0, b_out=8.0, with_c=False))
    code, out, _ = run(["prices", "--check", "--registry", files["old"], "--today", DAY] + routes(files, lacking))
    assert code == 3
    assert out.endswith("task  primary  current_primary\n----  -------  ---------------\nt2    v/c      none\n")


def test_cost_blind_lists_no_task_for_a_lower_price(files):
    code, out, _ = run(["prices", "--check", "--registry", files["old"], "--today", DAY, "--flavor", "cost_blind"]
                       + routes(files))
    assert code == 3  # the stale and undated prices of old.json
    assert out.endswith(f"current:  {files['current']}\nflavor:   cost_blind\n\nno task's primary changes\n")


def test_a_route_change_alone_exits_3_on_a_fresh_dated_registry(files):
    fresh = write(files["dir"] / "fresh.json", current_registry(b_in=2.0, b_out=8.0))
    assert all(m.price_as_of is not None for m in Registry.load(fresh).models)
    assert Registry.load(fresh).stale_prices(date(2026, 12, 31), 90) == ()
    code, out, err = run(["prices", "--check", "--registry", fresh, "--today", DAY] + routes(files))
    assert (code, err) == (3, "")
    assert out == (HEAD.format(path=fresh, days=90) + NONE_LINE + "\n"
                   f"current:  {files['current']}\nflavor:   cost_effective\n\n"
                   "task  primary  current_primary\n"
                   "----  -------  ---------------\n"
                   "t1    v/a      v/b\n")


def test_a_task_no_model_clears_is_listed_as_none_then_the_model_the_current_file_adds(files):
    stats = Stats.load(files["stats"])
    stats.add("t4", "v/d", 95, 100)
    stats_path = files["dir"] / "stats-d.json"
    stats.save(stats_path)
    tasks = json.loads(Path(files["tasks"]).read_text(encoding="utf-8"))
    tasks["tasks"].append(dict(tasks["tasks"][0], name="t4"))
    tasks_path = write(files["dir"] / "tasks-d.json", tasks)
    fresh = write(files["dir"] / "fresh.json", current_registry(b_in=2.0, b_out=8.0))
    adding = current_registry(b_in=2.0, b_out=8.0)
    adding["models"].append(model("v/d", "y", 1.5, 6.0))
    adding_path = write(files["dir"] / "adding.json", adding)
    code, out, err = run(["prices", "--check", "--registry", fresh, "--today", DAY, "--current", adding_path,
                          "--tasks", tasks_path, "--stats", str(stats_path), "--priors", files["priors"]])
    assert (code, err) == (3, "")
    assert out == (HEAD.format(path=fresh, days=90) + NONE_LINE + "\n"
                   f"current:  {adding_path}\nflavor:   cost_effective\n\n"
                   "task  primary  current_primary\n"
                   "----  -------  ---------------\n"
                   "t4    none     v/d\n")
    tasks, stats = load_tasks(tasks_path), Stats.load(stats_path)
    with pytest.raises(NoModelClearsBar):
        Router(Registry.load(fresh), tasks, stats, None).select("t4")
    assert Router(Registry.load(adding_path), tasks, stats, None).select("t4").primary == "v/d"


# --- bad input ---------------------------------------------------------------------------------------------

NEEDS_CURRENT = ("error: --flavor, --tasks, --stats and --priors need --current: prices --check reads them only to "
                 "compare each task's route at the two registries' prices")


@pytest.mark.parametrize("extra, line, usage", [
    (["--max-age-days", "-1"], "error: argument --max-age-days: must be an integer >= 0, got '-1'", True),
    (["--max-age-days", "x"], "error: argument --max-age-days: must be an integer >= 0, got 'x'", True),
    (["--today", "2026-02-30"], "error: argument --today: must be a YYYY-MM-DD day, got '2026-02-30'", True),
    (["--today", "20261231"], "error: argument --today: must be a YYYY-MM-DD day, got '20261231'", True),
    (["--flavor", "bogus"], "error: argument --flavor: invalid choice: ", True),
    (["--flavor", "cost_blind"], NEEDS_CURRENT, False),
    (["--tasks", "t.json"], NEEDS_CURRENT, False),
    (["--stats", "s.json"], NEEDS_CURRENT, False),
    (["--priors", "p.json"], NEEDS_CURRENT, False),
])
def test_each_bad_option_exits_2_with_its_line(files, extra, line, usage):
    code, out, err = run(["prices", "--check", "--registry", files["old"]] + extra)
    assert (code, out) == (2, "")
    assert err.splitlines()[-1].startswith(line)
    assert err.startswith("usage: ") == usage


def test_prices_without_check_is_a_usage_error(files):
    code, out, err = run(["prices", "--registry", files["old"]])
    assert (code, out) == (2, "")
    assert err.startswith("usage: ") and err.splitlines()[-1] == "error: the following arguments are required: --check"


def test_a_bad_file_exits_2_before_anything_is_printed(files):
    bad = files["dir"] / "bad.json"
    bad.write_text("{", encoding="utf-8")
    missing = str(files["dir"] / "missing.json")
    for argv in (["--registry", missing], ["--registry", str(bad)], ["--registry", files["old"]] + routes(files, str(bad)),
                 ["--registry", files["old"]] + routes(files, missing),
                 ["--registry", files["old"], "--current", files["current"], "--tasks", missing]):
        code, out, err = run(["prices", "--check", "--today", DAY] + argv)
        assert (code, out) == (2, ""), argv
        assert len(err.splitlines()) == 1 and err.startswith("error: "), argv


@pytest.mark.parametrize("option", ["--stats", "--priors"])
def test_a_stats_or_priors_file_of_bad_json_exits_2_before_anything_is_printed(files, option):
    bad = files["dir"] / "bad.json"
    bad.write_text("{", encoding="utf-8")
    argv = routes(files)
    argv[argv.index(option) + 1] = str(bad)
    code, out, err = run(["prices", "--check", "--registry", files["old"], "--today", DAY] + argv)
    assert (code, out) == (2, "")
    assert len(err.splitlines()) == 1 and err.startswith("error: ")


# --- the spec and the note ---------------------------------------------------------------------------------

def test_design_states_v1_730_in_10_and_the_changelog_the_version():
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    ten = design[design.index("## 10. "):design.index("## 11. ")]
    lines = ten.splitlines()
    lead = ("- v1.730 `prices --check [--registry PATH] [--max-age-days N] [--today DAY] [--current PATH [--flavor "
            "cost_effective|cost_blind] [--tasks PATH] [--stats PATH] [--priors PATH]]` (row PRICE1c, 4.1 v1.716): ")
    [mine] = [line for line in lines if line.startswith(lead)]
    at = lines.index(mine)
    # v1.733 (row PRICE1e) adds the seventh sub-bullet
    subs = lines[at + 1:at + 8]
    names = [line.split(":", 1)[0].split(",")[0].split(" (")[0] for line in subs]
    assert names == ["  - Order of checks", "  - The day", "  - Output on stdout", "  - Exit", "  - Tests",
                     "  - Not in this version", "  - v1.733 expired prices"]
    # from v1.773 (row P2c3) 10 v1.773's sub-bullet comes before the demo command
    assert lines[at + 8].startswith("  - v1.773 the refreshed packaged price (row P2c, part P2c3; ")
    assert lines[at + 9].startswith("- `demo [--out DIR] [--budgets FILE]`")
    for kept in (NEEDS_CURRENT[len("error: "):], "`no stale or undated price`", "`no task's primary changes`",
                 "row PRICE1d", "`model_routing.__all__` is unchanged", "the first command that reads a price's date"):
        assert sum(line.count(kept) for line in [mine] + subs) >= 1, kept
    [codes] = [line for line in lines if line.startswith("- Exit codes: ")]
    assert ("(v1.140), on `prices --check` a listed stale, undated or (v1.733) expired price or a task whose primary "
            "changes (v1.730), on `promote` ") in codes
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").rstrip("\n").splitlines()
    # v1.731 (row PRICE1d) adds the next line and leads the Status line; tests/test_prices_check_docs.py pins both
    [entry] = [line for line in changelog if line.startswith("- v1.730 (2026-11-29): spec, code and tests (10, row PRICE1c). ")]
    status = design.splitlines()[2]
    # from v1.735 (row CHAIN2c) the Status line holds v1.735 to v1.731, so v1.730's clause is in CHANGELOG.md alone
    assert "; v1.730, " not in status
    assert "(row CHAIN1h)" not in status and status.endswith("; earlier versions are in CHANGELOG.md)")
    for line in [mine, codes, entry] + subs:
        assert len(line.encode("utf-8")) <= 6_000 and "\u2014" not in line and "\u2013" not in line


def test_the_price_lesson_says_the_command_ships():
    text = (ROOT / "research" / "production-lessons.md").read_text(encoding="utf-8")
    lesson = text[text.index("\n### The price of a given score falls fast and unevenly"):]
    line = [x for x in lesson.splitlines() if x.startswith("- In this library: ")][0]
    assert ("From v1.730 `model-routing prices --check` lists the models whose price was read longer ago than "
            "`--max-age-days` (default 90) and those with no date, and with `--current FILE` the tasks whose `select` "
            "primary differs at that file's prices, exiting 3 when it lists any, so a scheduled job can fail on a price "
            "to check; it runs when the caller runs it.") in line
    assert "; a price with no end date never warns there, however old." in line
    assert "The change left" not in line and "no command reads the date yet" not in line
