"""A date per registry row for when its price was read (DESIGN 4.1 and 9 v1.716, row PRICE1a)."""

import dataclasses
import io
import json
from contextlib import redirect_stderr, redirect_stdout
from datetime import date, datetime
from pathlib import Path

import pytest

from model_routing import DATA_DIR, Model, Registry
from model_routing.cli import main

ROOT = Path(__file__).resolve().parents[1]
NOTE = ROOT / "research" / "production-lessons.md"
READ = date(2026, 10, 29)


def model(**extra):
    return Model("v/m", "v", 1.0, 2.0, 100_000, **extra)


def row(model_id, family="v", **extra):
    data = {"id": model_id, "family": family, "price_in": 1.0, "price_out": 2.0,
            "context_window": 100_000, "source": "https://example.org/prices"}
    data.update(extra)
    return {key: value for key, value in data.items() if not (key == "family" and value is None)}


def load(tmp_path, rows, **top):
    path = tmp_path / "models.json"
    path.write_text(json.dumps(dict({"version": "1", "currency": "USD", "models": rows}, **top)),
                    encoding="utf-8")
    return Registry.load(path)


# --- the field ----------------------------------------------------------------------------------------------

def test_price_as_of_is_the_last_field_and_defaults_to_not_stated():
    names = [f.name for f in dataclasses.fields(Model)]
    # each index below one further from v1.805 (row FIT2), which adds max_input_tokens as the last field
    # each index from the end two further from v1.806 (row CACHE6a), which adds two last fields
    assert names[-9:-7] == ["cache_ttl_s", "price_as_of"]  # the last field until v1.765 adds the two batch rates, v1.789 the two rate limits
    plain = model()
    assert plain.price_as_of is None
    assert list(dataclasses.asdict(plain))[-8] == "price_as_of"
    assert model(price_as_of="2026-10-29").price_as_of == "2026-10-29"
    assert model(price_as_of="2024-02-29").price_as_of == "2024-02-29"  # a leap day exists


@pytest.mark.parametrize("value", [
    "2026-11-31", "2026-02-30", "2025-02-29", "0000-01-01", "2026/10/29", "20261029", "2026-10-29T00:00",
    " 2026-10-29", "2026-10-29 ", "2026-1-29", "", date(2026, 10, 29), datetime(2026, 10, 29), 20261029, True,
    ["2026-10-29"]])
def test_a_value_that_is_not_a_real_iso_day_raises_naming_the_field(value):
    with pytest.raises(ValueError, match="price_as_of"):
        model(price_as_of=value)


# --- the age ------------------------------------------------------------------------------------------------

def test_the_age_is_the_whole_days_from_the_date_to_today():
    dated = model(price_as_of="2026-10-29")
    assert dated.price_age_days(READ) == 0
    assert dated.price_age_days(date(2026, 10, 30)) == 1
    assert dated.price_age_days(date(2027, 1, 27)) == 90
    assert dated.price_age_days(date(2026, 10, 28)) == -1  # a date after today
    assert dated.price_age_days(datetime(2026, 10, 30, 23, 59, 59)) == 1  # a datetime counts as its date
    assert model().price_age_days(READ) is None


@pytest.mark.parametrize("today", ["2026-10-30", 20261030, None, 1.5])
def test_a_today_that_is_not_a_date_raises_typeerror(today):
    with pytest.raises(TypeError):
        model(price_as_of="2026-10-29").price_age_days(today)
    with pytest.raises(TypeError):
        model().price_age_days(today)  # checked even when no date is stated, as price_expired does


# --- the stale models ---------------------------------------------------------------------------------------

def stale_registry():
    return Registry([
        Model("v/old", "v", 1.0, 2.0, 100_000, price_as_of="2026-01-01"),
        Model("v/undated", "v", 1.0, 2.0, 100_000),
        Model("v/edge", "v", 1.0, 2.0, 100_000, price_as_of="2026-07-31"),
        Model("v/new", "v", 1.0, 2.0, 100_000, price_as_of="2026-10-29"),
        Model("v/older", "v", 1.0, 2.0, 100_000, price_as_of="2025-06-30"),
        Model("v/future", "v", 1.0, 2.0, 100_000, price_as_of="2027-01-01"),
    ])


def test_stale_prices_are_the_dated_models_older_than_the_age_in_file_order():
    registry = stale_registry()
    # 2026-07-31 to 2026-10-29 is 90 days: exactly the age is not stale, one more day is
    assert [m.id for m in registry.stale_prices(READ, 90)] == ["v/old", "v/older"]
    assert [m.id for m in registry.stale_prices(READ, 89)] == ["v/old", "v/edge", "v/older"]
    assert [m.id for m in registry.stale_prices(READ, 0)] == ["v/old", "v/edge", "v/older"]
    assert [m.id for m in registry.stale_prices(date(2026, 10, 30), 0)] == ["v/old", "v/edge", "v/new", "v/older"]
    assert registry.stale_prices(READ, 10_000) == ()
    assert isinstance(registry.stale_prices(READ, 90), tuple)
    assert Registry([]).stale_prices(READ, 90) == ()


@pytest.mark.parametrize("age, error", [
    (True, TypeError), (False, TypeError), (90.0, TypeError), ("90", TypeError), (None, TypeError),
    (-1, ValueError)])
def test_an_age_that_is_not_an_int_of_at_least_0_raises_before_today_is_read(age, error):
    for registry in (stale_registry(), Registry([])):
        with pytest.raises(error, match="max_age_days"):
            registry.stale_prices(READ, age)
        with pytest.raises(error, match="max_age_days"):
            registry.stale_prices("not a date", age)


def test_a_today_that_is_not_a_date_raises_typeerror_in_stale_prices():
    with pytest.raises(TypeError):
        stale_registry().stale_prices("2026-10-29", 90)


# --- Registry.load ------------------------------------------------------------------------------------------

def test_a_row_takes_its_own_date_or_else_the_files_as_of(tmp_path):
    registry = load(tmp_path, [row("v/own", price_as_of="2026-11-17"), row("v/file"),
                               row("v/null", price_as_of=None)], as_of="2026-10-29")
    assert [m.price_as_of for m in registry.models] == ["2026-11-17", "2026-10-29", None]


@pytest.mark.parametrize("top", [{}, {"as_of": None}, {"as_of": "2026-13-01"}, {"as_of": "Oct 29, 2026"},
                                 {"as_of": 20261029}, {"as_of": ["2026-10-29"]}, {"as_of": "2026-10-29T00:00"}])
def test_a_files_as_of_that_is_no_real_iso_day_dates_no_row_and_raises_nothing(tmp_path, top):
    registry = load(tmp_path, [row("v/file"), row("v/own", price_as_of="2026-11-17")], **top)
    assert [m.price_as_of for m in registry.models] == [None, "2026-11-17"]


@pytest.mark.parametrize("value", ["2026-02-30", "2026/10/29", 20261029, True, ""])
def test_an_invalid_row_date_names_the_file(tmp_path, value):
    with pytest.raises(ValueError, match="models.json") as caught:
        load(tmp_path, [row("v/m", price_as_of=value)], as_of="2026-10-29")
    assert "price_as_of" in str(caught.value)


def test_variants_keep_their_rows_date_and_a_fine_tune_never_takes_its_bases(tmp_path):
    registry = load(tmp_path, [
        row("v/base", price_as_of="2026-11-17", variants={"high": {}}),
        row("acme/ft", family=None, base_model="v/base", deployment="self_hosted"),
        row("acme/ft2", family=None, base_model="v/base", deployment="self_hosted", price_as_of=None),
    ], as_of="2026-10-29")
    dates = {m.id: m.price_as_of for m in registry.models}
    assert dates == {"v/base": "2026-11-17", "v/base@high": "2026-11-17", "acme/ft": "2026-10-29", "acme/ft2": None}


def test_models_with_and_without_a_date_round_trip_through_asdict(tmp_path):
    made = [model(), Model("v/n", "v", 1.0, 2.0, 100_000, price_as_of="2026-11-17")]
    back = load(tmp_path, [dataclasses.asdict(m) for m in made], as_of="2026-10-29")
    assert back.models == tuple(made)


def test_the_shipped_registry_dates_every_model_by_its_own_price_as_of():  # `..._by_its_as_of` until v1.777
    # from v1.773 (row P2c3, 4.1 v1.773) every model but `openai/gpt-5.6-sol`, whose row states 2026-12-02; from
    # v1.777 (row P3d, 4.1 v1.777) every row states 2026-12-03, the day its page was read again, so the file's
    # `as_of` dates none of them
    raw = json.loads((DATA_DIR / "models.json").read_text(encoding="utf-8"))
    assert raw["as_of"] == "2026-10-29"
    assert [(r["id"], r["price_as_of"]) for r in raw["models"]] == [(r["id"], "2026-12-03") for r in raw["models"]]
    registry = Registry.load(DATA_DIR / "models.json")
    assert {m.price_as_of for m in registry.models} == {"2026-12-03"}
    assert len(registry.models) == len(raw["models"])
    assert registry.stale_prices(date(2026, 12, 3), 0) == ()
    assert registry.stale_prices(date(2027, 1, 28), 90) == registry.stale_prices(date(2027, 3, 3), 90) == ()
    assert [m.id for m in registry.stale_prices(date(2027, 3, 4), 90)] == [m.id for m in registry.models]


# --- defaults unchanged -------------------------------------------------------------------------------------

def run(args):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


def test_no_command_output_reads_the_date(cli_files, tmp_path):
    raw = json.loads(cli_files["registry"].read_text(encoding="utf-8"))
    dated = dict(raw, as_of="1999-01-01", models=[dict(r, price_as_of="1999-01-01") for r in raw["models"]])
    dated_path = tmp_path / "dated.json"
    dated_path.write_text(json.dumps(dated), encoding="utf-8")
    assert {m.price_as_of for m in Registry.load(dated_path).models} == {"1999-01-01"}
    assert {m.price_as_of for m in Registry.load(cli_files["registry"]).models} == {None}
    delegate = ["delegate", "judge", "--parent", "fiction/best", "--context-tokens", "1000",
                "--brief-tokens", "100", "--result-tokens", "50"]
    for args in (["select", "judge"], ["select", "judge", "--json"], delegate, delegate + ["--json"]):
        files = [[f"--{flag}", str(path)] for flag, path in cli_files.items()]
        plain = run(args + [part for pair in files for part in pair])
        assert plain[0] == 0 and plain[1]
        files = [[f"--{flag}", str(dated_path if flag == "registry" else path)] for flag, path in cli_files.items()]
        assert run(args + [part for pair in files for part in pair]) == plain


# --- the note -----------------------------------------------------------------------------------------------

def test_the_price_drift_lesson_says_what_ships_and_what_is_planned():
    text = NOTE.read_text(encoding="utf-8")
    lesson = text[text.index("\n### The price of a given score falls fast and unevenly"):]
    line = [x for x in lesson.splitlines() if x.startswith("- In this library: ")][0]
    # review iter-656 should-fix 1 (row T74): from v1.773 the shipped `openai/gpt-5.6-sol` row states its own date, so
    # the file's `as_of` is the fallback for a row with none, no longer the one date of every shipped price
    assert ("From v1.716 a registry row may state `price_as_of`, the day its price was read, and a row that leaves it "
            "out takes the file's top-level `as_of`, the fallback date for a row with no date of its own (in the shipped "
            "registry a row whose price was read on a later day states its own), so `Registry.stale_prices` lists the "
            "models whose price was read longer ago than a set number of days.") in line
    assert "gives for all its prices" not in text  # v1.716's clause, which said the file's `as_of` dated every price
    raw = json.loads((DATA_DIR / "models.json").read_text(encoding="utf-8"))
    own = [r["price_as_of"] for r in raw["models"] if "price_as_of" in r]
    assert own and all(date.fromisoformat(day) > date.fromisoformat(raw["as_of"]) for day in own)
    # until v1.777 (row P3d) some rows fell back to the file's date (`len(own) < len(raw["models"])`); from v1.777
    # every row was read on a later day and states its own
    assert len(own) == len(raw["models"])
    assert "which no code reads" not in text
    assert "a date per registry row" not in line
    # v1.729 (row PRICE1b) ships the report column and v1.730 (row PRICE1c) the command; tests/test_report_current_prices.py
    # and tests/test_prices_check.py pin their sentences
    assert "The change left" not in line
