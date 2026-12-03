"""DESIGN 10 v1.733 (row PRICE1e): `model-routing prices --check` also lists each model whose stated price end date
has passed, flagged `expired`, in a fifth column `price_valid_until`, and prints `no stale, undated or expired price`
when it lists none.

The fiction registry `ends.json` dates its rows by its file's `as_of`, 2026-12-01, so on 2026-12-31 a row's price is
30 days old unless it states its own date: v/a states `price_valid_until` 2026-12-30, the day before; v/b 2026-12-31,
the day itself, so it is not listed; v/c states `price_as_of` 2026-09-01, 121 days old, and ends 2026-11-30, so it is
both stale and expired; v/d states no date and ends 2026-12-01; v/e states no end date and is 30 days old.
"""

import contextlib
import io
import json
from datetime import date
from pathlib import Path

import pytest

from model_routing import DATA_DIR, Registry
from model_routing.cli import main
from pinned_registry import PINNED_MODELS
from test_prices_check import listed

ROOT = Path(__file__).resolve().parents[1]
DAY = "2026-12-31"
NONE_LINE = "no stale, undated or expired price\n"


def run(argv, today=None):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv, today=today)
    return code, out.getvalue(), err.getvalue()


def row(model_id, family, **extra):
    return dict({"id": model_id, "family": family, "price_in": 1.0, "price_out": 4.0, "context_window": 100_000},
                **extra)


def registry(*rows):
    return {"version": "t", "as_of": "2026-12-01", "currency": "USD", "models": list(rows)}


ENDS = registry(row("v/a", "v", price_valid_until="2026-12-30"), row("v/b", "w", price_valid_until="2026-12-31"),
                row("v/c", "x", price_as_of="2026-09-01", price_valid_until="2026-11-30"),
                row("v/d", "y", price_as_of=None, price_valid_until="2026-12-01"), row("v/e", "z"))


@pytest.fixture
def ends(tmp_path):
    path = tmp_path / "ends.json"
    path.write_text(json.dumps(ENDS), encoding="utf-8")
    return str(path)


def head(path, day=DAY, days=90):
    return f"registry: {path}\ntoday:    {day}\nmax_age:  {days} days\n\n"


TABLE = ("model  price_as_of  age_days  price_valid_until  flag\n"
         "-----  -----------  --------  -----------------  ---------------\n"
         "v/a    2026-12-01   30        2026-12-30         expired\n"
         "v/c    2026-09-01   121       2026-11-30         stale,expired\n"
         "v/d    -            -         2026-12-01         undated,expired\n")


def test_an_ended_price_is_listed_expired_with_the_stale_and_undated_ones_in_file_order(ends):
    code, out, err = run(["prices", "--check", "--registry", ends, "--today", DAY])
    assert (code, err) == (3, "")
    assert out == head(ends) + TABLE
    # the list the command reads is the one `select` warns from
    assert [m.id for m in Registry.load(ends).expired_prices(date(2026, 12, 31))] == ["v/a", "v/c", "v/d"]


def test_a_price_valid_through_the_day_itself_is_not_listed(ends):
    _, out, _ = run(["prices", "--check", "--registry", ends, "--today", DAY])
    assert "v/b" not in listed(out) and "v/e" not in listed(out)
    # on its end day v/a is not listed either; the day after, it is
    _, out, _ = run(["prices", "--check", "--registry", ends, "--today", "2026-12-30"])
    assert "v/a" not in listed(out) and listed(out) == ["v/c", "v/d"]
    assert not Registry.load(ends).get("v/b").price_expired(date(2026, 12, 31))


def test_a_registry_path_holding_the_model_ids_lists_the_same_rows(tmp_path):
    # row T67: the `registry:` line holds `v/b` and `v/e` here, neither of which the table lists
    path = tmp_path / "v" / "b" / "v" / "e" / "ends.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(ENDS), encoding="utf-8")
    code, out, err = run(["prices", "--check", "--registry", str(path), "--today", DAY])
    assert (code, err, out) == (3, "", head(str(path)) + TABLE)
    assert "v/b" in out and "v/e" in out
    assert listed(out) == ["v/a", "v/c", "v/d"]


def test_an_expired_price_alone_exits_3_at_an_age_no_model_passes(ends, tmp_path):
    path = tmp_path / "one.json"
    path.write_text(json.dumps(registry(row("v/a", "v", price_valid_until="2026-12-30"), row("v/e", "z"))),
                    encoding="utf-8")
    for age in ("90", "1000"):
        code, out, err = run(["prices", "--check", "--registry", str(path), "--today", DAY, "--max-age-days", age])
        assert (code, err) == (3, "")
        assert out == (head(str(path), days=int(age))
                       + "model  price_as_of  age_days  price_valid_until  flag\n"
                         "-----  -----------  --------  -----------------  -------\n"
                         "v/a    2026-12-01   30        2026-12-30         expired\n")


def test_the_age_moves_the_stale_part_of_a_flag_and_not_the_expired_part(ends):
    _, out, _ = run(["prices", "--check", "--registry", ends, "--today", DAY, "--max-age-days", "121"])
    rows = [line.split() for line in out.split("\n\n", 1)[1].splitlines()[2:]]
    assert rows == [["v/a", "2026-12-01", "30", "2026-12-30", "expired"],
                    ["v/c", "2026-09-01", "121", "2026-11-30", "expired"],
                    ["v/d", "-", "-", "2026-12-01", "undated,expired"]]
    _, out, _ = run(["prices", "--check", "--registry", ends, "--today", DAY, "--max-age-days", "29"])
    rows = [line.split() for line in out.split("\n\n", 1)[1].splitlines()[2:]]
    assert [r[0] for r in rows] == ["v/a", "v/b", "v/c", "v/d", "v/e"]
    assert [r[-1] for r in rows] == ["stale,expired", "stale", "stale,expired", "undated,expired", "stale"]
    assert rows[1][3] == "2026-12-31" and rows[4][3] == "-"


def test_today_comes_from_the_option_then_from_main(ends):
    stated = run(["prices", "--check", "--registry", ends, "--today", DAY])
    assert run(["prices", "--check", "--registry", ends], today=date(2026, 12, 31)) == stated
    code, out, _ = run(["prices", "--check", "--registry", ends], today=date(2026, 11, 30))
    # on 2026-11-30 nothing has ended and nothing is stale, but v/d has no date
    assert code == 3 and out.split("\n\n", 1)[1].splitlines()[2:] == [
        "v/d    -            -         2026-12-01         undated"]


def test_a_registry_with_nothing_to_list_prints_the_new_line_and_exits_0(tmp_path):
    path = tmp_path / "fresh.json"
    path.write_text(json.dumps(registry(row("v/b", "w", price_valid_until="2026-12-31"), row("v/e", "z"))),
                    encoding="utf-8")
    assert run(["prices", "--check", "--registry", str(path), "--today", DAY]) == (0, head(str(path)) + NONE_LINE, "")


# --- the packaged registry ---------------------------------------------------------------------------------

PACKAGED = "registry: the packaged models.json\ntoday:    {day}\nmax_age:  90 days\n\n"


def test_the_packaged_registry_lists_no_ended_price_from_v1_773():
    # until v1.773 (row P2c3) it listed `openai/gpt-5.6-sol  2026-10-29   31        2026-11-21         expired` on
    # 2026-11-29 with exit 3; its row now states no end date (9 v1.773), so no packaged price ends on any day
    for day in ("2026-11-22", "2026-11-29", "2026-12-02", "2026-12-03"):  # 2026-12-03 from v1.777 (row P3d)
        assert run(["prices", "--check", "--today", day]) == (0, PACKAGED.format(day=day) + NONE_LINE, ""), day
    registry = Registry.load(DATA_DIR / "models.json")
    assert registry.get("openai/gpt-5.6-sol").price_valid_until is None
    assert not any(m.price_valid_until for m in registry.models)
    assert registry.expired_prices(date(2100, 1, 1)) == ()


def test_the_packaged_registry_lists_none_on_2026_11_21_and_every_model_on_2027_01_28():
    # from v1.773 (row P2c3, 10 v1.773): on 2027-01-28 every model but `openai/gpt-5.6-sol`, whose row stated its
    # own `price_as_of`, 2026-12-02, and on 2027-03-03 all twelve; until v1.773 2026-11-22 exited 3 and that model
    # was `stale,expired` on 2027-01-28. From v1.777 (row P3d, 10 v1.777) every row states 2026-12-03 and no end
    # date, so 2027-01-28 to 2027-03-03 list none and 2027-03-04, the 91st day, all twelve `stale` alone
    assert run(["prices", "--check", "--today", "2026-11-21"]) == (0, PACKAGED.format(day="2026-11-21") + NONE_LINE, "")
    assert run(["prices", "--check", "--today", "2026-11-22"])[0] == 0
    packaged = Registry.load(DATA_DIR / "models.json").models
    for day in ("2027-01-28", "2027-03-02", "2027-03-03"):
        assert run(["prices", "--check", "--today", day]) == (0, PACKAGED.format(day=day) + NONE_LINE, ""), day
    code, out, _ = run(["prices", "--check", "--today", "2027-03-04"])
    rows = [line.split() for line in out.split("\n\n", 1)[1].splitlines()[2:]]
    assert code == 3 and [r[0] for r in rows] == [m.id for m in packaged]
    for r in rows:
        age = (date(2027, 3, 4) - date.fromisoformat("2026-12-03")).days
        assert r[1:] == ["2026-12-03", str(age), "-", "stale"] and age == 91, r


def test_selects_warning_is_unchanged(tmp_path, monkeypatch):
    # from v1.773 (row P2c3, 10 v1.773) on tests/pinned_models.json, the packaged bytes before v1.773, whose
    # `openai/gpt-5.6-sol` row still states 2026-11-21; the packaged registry warns on no day
    monkeypatch.chdir(tmp_path)
    _, _, err = run(["select", "faithfulness_judge", "--registry", str(PINNED_MODELS)], today=date(2026, 11, 29))
    assert ("warning: list price of openai/gpt-5.6-sol was stated valid through 2026-11-21; check the vendor page "
            "and update the registry") in err.splitlines()
    for day in (date(2026, 11, 29), date(2026, 12, 2)):
        _, _, err = run(["select", "faithfulness_judge"], today=day)
        assert not any(line.startswith("warning:") for line in err.splitlines()), day


# --- the spec and the note ---------------------------------------------------------------------------------

def test_design_states_v1_733_in_10_and_the_changelog_the_version():
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    ten = design[design.index("\n## 10. "):design.index("\n## 11. ")].splitlines()
    [mine] = [line for line in ten if line.startswith("  - v1.733 expired prices (row PRICE1e): ")]
    assert ten[ten.index(mine) - 1].startswith("  - Not in this version: `--json`; README's sentence and transcript, ")
    # from v1.773 (row P2c3) 10 v1.773's sub-bullet follows it, then the demo command
    assert ten[ten.index(mine) + 1].startswith("  - v1.773 the refreshed packaged price (row P2c, part P2c3; ")
    assert ten[ten.index(mine) + 2].startswith("  - v1.777 every packaged row dated (row P3, part P3d; ")  # v1.777
    assert ten[ten.index(mine) + 3].startswith("- `demo [--out DIR] [--budgets FILE]`")
    for kept in ("`Registry.expired_prices(day)`", "`price_valid_until` (`-` when the row states none)",
                 "`stale`, `undated`, `expired`, `stale,expired` or `undated,expired`",
                 "the line is `no stale, undated or expired price`, where v1.730 printed `no stale or undated price`",
                 "`--max-age-days` does not move it", "so an expired price alone exits 3",
                 "Tests (tests/test_prices_check_expired.py): "):
        assert mine.count(kept) == 1, kept
    [later] = [line for line in ten if line.startswith("  - Not in this version: `--json`; ")]
    assert ("v1.15's `price_valid_until`, which `select`, `delegate` and `evaluate` warn on and this command reads "
            "from v1.733 (below, row PRICE1e);") in later
    assert "this command does not read" not in later
    [out] = [line for line in ten if line.startswith("  - Output on stdout: three `key: value` lines")]
    assert out.count("otherwise the one line `no stale or undated price`. From v1.733 (below, row PRICE1e) the table "
                     "has a fifth column, `price_valid_until`, and an `expired` flag, and that line is `no stale, undated "
                     "or expired price`. With `--current`, ") == 1
    [codes] = [line for line in ten if line.startswith("- Exit codes: ")]
    assert ("on `prices --check` a listed stale, undated or (v1.733) expired price or a task whose primary changes "
            "(v1.730), ") in codes
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").rstrip("\n").splitlines()
    [entry] = [line for line in changelog if line.startswith("- v1.733 (2026-11-29): ")]
    assert entry.startswith("- v1.733 (2026-11-29): spec, code, docs and tests (5.2, 10, row PRICE1e). ")
    status = design.splitlines()[2]
    # from v1.734 (row CHAIN2a) the v1.733 clause came second, after v1.734's; from v1.735 (row CHAIN2c) third;
    # from v1.738 (row DOC57) it is in CHANGELOG.md alone
    assert "; v1.733, " not in status and "(row PRICE1e)" not in status
    for line in (mine, later, out, codes, entry, status):
        assert line.isascii() and len(line.encode("utf-8")) <= 6_000
    assert len(entry.encode("utf-8")) <= 600


def test_the_cli_help_and_the_price_lesson_name_the_expired_check():
    out = io.StringIO()
    with contextlib.redirect_stdout(out), pytest.raises(SystemExit):
        main(["--help"])
    assert "list stale, undated and expired prices" in " ".join(out.getvalue().split())
    text = (ROOT / "research" / "production-lessons.md").read_text(encoding="utf-8")
    lesson = text[text.index("\n### The price of a given score falls fast and unevenly"):]
    line = [x for x in lesson.splitlines() if x.startswith("- In this library: ")][0]
    assert ("; it runs when the caller runs it. From v1.733 it also lists each model whose `price_valid_until` has "
            "passed, the end date `select` warns on.") in line
