"""DESIGN 4.3 v1.1204 (row CL1): `consensus_labels` refuses a reference judge's name with white space at either end, or
of white space alone, in the words its argument check gives an empty one, now with the rule added, before any grade row
is read, so `consensus-labels --judges 'acme/j1, beta/j2'` exits 2 naming the list, where it blamed the grades file."""
import inspect
import json
from pathlib import Path

import pytest

import model_routing
from model_routing import Model, Registry
from model_routing import stats as stats_module
from model_routing.cli import main
from model_routing.stats import consensus_labels

from test_readme import package_lines

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
README = ROOT / "README.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
MARK = "restated at v1.1204, row CL1"
LEAD = "- v1.1204 a reference judge's name with no white space at either end (row CL1, "
ADDED_V1_1204 = 8  # the lines v1.1204's code adds to model_routing/*.py, all in stats.py
A, B = "acme/j1", "beta/j2"
WORDS = "judges must be a list or tuple of two or more distinct non-empty names with no white space at either end, got "
OLD_WORDS = "judges must be a list or tuple of two or more distinct non-empty names, got "


class Name(str):
    pass


class Lie(str):
    """A ``str`` subclass whose own ``strip`` returns itself, so only ``str.strip`` sees its white space."""

    def strip(self, chars=None):
        return self


def _no_dash(text):
    return not any(dash in text for dash in NO_DASH)


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _grades(a=A, b=B):
    """The probe's grades: two judges, two reruns, ten items, every grade `yes`."""
    return [{"task": "t", "item": f"i{i}", "judge": j, "rerun": r, "grade": "yes"}
            for i in range(10) for j in (a, b) for r in range(2)]


def _refused(judges, **kwargs):
    with pytest.raises(ValueError) as info:
        consensus_labels(_grades(), judges, reruns=2, **kwargs)
    return str(info.value)


PADDED = [[A, " " + B], [A + " ", B], [" " + A, B], [A, B + "\t"], [A, B + "\n"], [A, "  "], [A, "\u00a0" + B],
          (A, B, " " + A)]


# --- the rule --------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("judges", PADDED, ids=repr)
def test_each_padded_name_is_refused_in_the_new_words(judges):
    assert _refused(judges) == WORDS + repr(judges)


@pytest.mark.parametrize("judges", PADDED, ids=repr)
def test_a_padded_name_is_refused_before_any_grade_row_is_read(judges):
    def rows():
        raise AssertionError("a grade row was read")
        yield  # pragma: no cover
    with pytest.raises(ValueError) as info:
        consensus_labels(rows(), judges, reruns=2)
    assert str(info.value) == WORDS + repr(judges)


def test_a_padded_name_is_refused_before_the_registry_check():
    registry = Registry([Model(A, "fam-a", 1.0, 2.0, 100_000), Model(B, "fam-b", 1.0, 2.0, 100_000),
                         Model("gen/writer", "fam-a", 3.0, 15.0, 100_000)])
    # A is of the generator's family, which the check refuses after the argument check
    assert _refused([A, " " + B], registry=registry, generator_model="gen/writer") == WORDS + repr([A, " " + B])
    assert "of the generator's family" in _refused([A, B], registry=registry, generator_model="gen/writer")


def test_a_str_subclass_whose_strip_returns_itself_is_refused():
    judges = [A, Lie(B + " ")]
    assert judges[1].strip() == B + " "
    assert _refused(judges) == WORDS + repr(judges)


def test_a_plain_subclass_name_is_taken():
    result = consensus_labels(_grades(), [A, Name(B)], reruns=2)
    assert result["passes"] and len(result["labels"]) == 10


@pytest.mark.parametrize("judges", [[A], [A, A], [A, ""], (A, A, B), [A, 3], []], ids=repr)
def test_the_values_v1_1203_refused_are_refused_in_the_new_words(judges):
    assert _refused(judges) == WORDS + repr(judges)
    assert OLD_WORDS not in _refused(judges)


def test_a_name_with_an_inner_space_is_taken_as_before():
    result = consensus_labels(_grades(b="beta j2"), [A, "beta j2"], reruns=2)
    assert result["passes"] and len(result["labels"]) == 10
    assert result["labels"][0]["consensus_models"] == [A, "beta j2"]


def test_the_good_judges_give_their_ten_labels():
    result = consensus_labels(_grades(), [A, B], reruns=2)
    assert result["passes"] and [x["item"] for x in result["labels"]] == [f"i{i}" for i in range(10)]


# --- the command -----------------------------------------------------------------------------------------------------

def _argv(tmp_path, flag):
    grades = tmp_path / "grades.jsonl"
    grades.write_text("".join(json.dumps(row) + "\n" for row in _grades()), encoding="utf-8")
    return ["consensus-labels", "--grades", str(grades), "--judges", flag, "--reruns", "2",
            "--out", str(tmp_path / "labels.jsonl")]


@pytest.mark.parametrize("flag", [f"{A}, {B}", f"{A} ,{B}", f" {A},{B}", f"{A},{B}\t", f"{A},  "], ids=repr)
def test_consensus_labels_refuses_each_padded_flag_on_one_error_line_and_writes_no_file(tmp_path, capsys, flag):
    assert main(_argv(tmp_path, flag)) == 2
    out, err = capsys.readouterr()
    assert out == "" and err == "error: " + WORDS + repr(flag.split(",")) + "\n"
    assert "rerun 0 is missing" not in err
    assert sorted(p.name for p in tmp_path.iterdir()) == ["grades.jsonl"]


def test_consensus_labels_writes_the_good_flags_ten_label_rows(tmp_path, capsys):
    assert main(_argv(tmp_path, f"{A},{B}")) == 0
    out, err = capsys.readouterr()
    assert err == "" and out.endswith(f"wrote 10 label rows to {tmp_path / 'labels.jsonl'}, every task at or above "
                                      "--min-agreement 0.9\n")
    rows = [json.loads(x) for x in (tmp_path / "labels.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [r["item"] for r in rows] == [f"i{i}" for i in range(10)] and rows[0]["consensus_models"] == [A, B]


# --- the code --------------------------------------------------------------------------------------------------------

def test_the_code_checks_each_judge_by_is_judge_name():
    source = inspect.getsource(consensus_labels)
    check = "or not all(_is_judge_name(j) for j in judges) or len(set(judges)) != len(judges)):  # DESIGN 4.3 v1.1204"
    assert source.count(check) == 1 and "isinstance(j, str) and j for j in judges" not in source
    assert source.count('raise ValueError("judges must be a list or tuple of two or more distinct non-empty names '
                        'with no white space "') == 1
    assert "From v1.1204 each reference judge's" in consensus_labels.__doc__
    helper = inspect.getsource(stats_module._is_judge_name)
    assert helper.count('return isinstance(value, str) and str.strip(value) != "" and '
                        'str.__eq__(str.strip(value), value)') == 1
    text = (ROOT / "model_routing" / "stats.py").read_text(encoding="utf-8")
    assert text.index("def _is_judge_name(") < text.index("def consensus_labels(")
    assert text.count("_is_judge_name(") == 2


def test_the_package_keeps_its_names_and_readme_s_package_line_stays():
    assert len(model_routing.__all__) == 93 and "_is_judge_name" not in model_routing.__all__
    assert package_lines(ROOT / "model_routing") == 15_640 + ADDED_V1_1204 == 15_648  # rounds to 16,000 (row L44)
    lines = (ROOT / "model_routing" / "stats.py").read_text(encoding="utf-8").split("\n")
    assert len(lines) - 1 == 1583 + ADDED_V1_1204
    assert all(len(x) <= 120 for x in lines if "v1.1204" in x)
    assert "about 16,000 lines" in README.read_text(encoding="utf-8").split("\n")[4]


# --- the spec --------------------------------------------------------------------------------------------------------

def _block():
    lines = _lines()
    [at] = [i for i, x in enumerate(lines) if x.startswith(LEAD)]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_follows_v1_1203_s_and_ends_4_3():
    lines, at, end = _block()
    start = max(i for i in range(at) if lines[i].startswith("- v1.1203 a results row's `task` and `model` checked "))
    assert all(x.startswith("  - ") for x in lines[start + 1:at])
    assert lines[at - 1].startswith("  - Tests (tests/test_calibrate_row_keys_v1_1203.py): ")
    assert lines[end] == "" and lines[end + 1] == "### 4.4 Priors (`priors.py`)"
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == "### 4.3 Quality statistics (`stats.py`)"
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Messages", "  - Readers", "  - No major version", "  - Unchanged", "  - Restated in place",
        "  - Code", "  - Tests (tests/test_consensus_judges_v1_1204.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and x.isascii()


def test_the_block_states_the_probe_and_the_words_the_code_gives():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    for words in ("`--judges acme/j1,beta/j2` wrote 10 label rows, exit 0",
                  "`error: task 't', item 'i0', judge ' beta/j2': rerun 0 is missing`",
                  "`error: judges must be a list or tuple of two or more distinct non-empty names, got [...]`",
                  "`" + WORDS + "<judges>`",
                  "`error: " + WORDS + repr([A, " " + B]) + "`",
                  "`str.strip(name)` is not empty and equals the name by `str.__eq__`",
                  "Stripping was weighed and not taken", "keeps its 93 names"):
        assert words in text, words


RESTATED = [
    ("  - arguments: `judges` is a `list` or `tuple` of at least two distinct non-empty `str`",
     "(from v1.1204 each with no white space at either end, read through `str` itself, or the check's `ValueError` "
     "names the list, 4.3 v1.1204; " + MARK + ");"),
    ("- v1.661 `consensus-labels --grades FILE --judges A,B --reruns N --out FILE ",
     "`--judges` is split at each comma, nothing stripped, and passed as the list `judges` (from v1.1204 a name with "
     "white space at either end, the ` beta/j2` of `acme/j1, beta/j2` say, is refused by `consensus_labels` before any "
     "grade row is checked, in 4.3 v1.1204's words, exit 2; " + MARK + ");"),  # "read" until review iter-1208 nit 1
]


@pytest.mark.parametrize("prefix, words", RESTATED, ids=["4.3 v1.660 arguments", "10 v1.661 lead"])
def test_each_restated_item_gains_its_parenthesis(prefix, words):
    [line] = [x for x in _lines() if x.startswith(prefix)]
    assert line.count(words) == 1 and line.count(MARK) == 1 and _no_dash(line) and len(line.encode()) <= 6000


def test_the_mark_appears_three_times():
    assert DESIGN.read_text(encoding="utf-8").count(MARK) == 3  # two restated items and the block's Restated item


LINE = ("- v1.1204 (2027-01-02): spec, code and tests (4.3, row CL1, SCOUT iter 940 probe). `consensus_labels` refuses "
        "a reference judge's name with white space at either end, or of white space alone, in the words its argument "
        "check gives an empty one, now `judges must be a list or tuple of two or more distinct non-empty names with no "
        "white space at either end, got <judges>`, so `consensus-labels --judges 'acme/j1, beta/j2'` exits 2 naming "
        "the list, where it blamed the grades file with `rerun 0 is missing`.")
CLAUSE = ("v1.1204, spec, code and tests: `consensus_labels` refuses a reference judge's name with white space at either "
          "end in the words it gives an empty one, so `consensus-labels --judges 'acme/j1, beta/j2'` names the list, "
          "where it blamed the grades file with `rerun 0 is missing` (row CL1)")


def test_the_changelog_ends_with_v1_1204_and_the_status_line_leads_with_it():
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-1] == LINE
    assert line[-2].startswith("- v1.1203 (2027-01-02): ")
    assert sum(x.startswith("- v1.1204 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (" + CLAUSE + "; v1.1203, spec, code and tests: ")
    assert status.endswith("(row STATSKEY1)" + END)
    assert "; v1.1199, " not in status and "(row RL2)" not in status
    assert status.count("; v1.") == 4 and _no_dash(status) and len(status.encode("utf-8")) <= 6000
