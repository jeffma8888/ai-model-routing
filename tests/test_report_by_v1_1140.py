"""DESIGN 8.3 v1.1140 (row REPBY1, SCOUT iter 1120 probe; 8.3 v1.584, v1.640, v1.643 and v1.1075, 4.3 v1.1095):
`report`'s `by` that is no `str` is refused in the words an unknown `str` key gets, `unknown report key <shown>; use
model, task, flavor, family, pricing_basis, basis, pinned_by, policy or tag:<key>`, the value shown by its `repr`
(stats.py's `_shown`), where to v1.1139 `by=None` or `by=5` ended in a bare `AttributeError` from `_grouper`'s
`by.startswith("tag:")` and `by=b"model"` in a `TypeError`, none naming the argument. A `str` subclass is taken, as at
v1.1139. Committed ahead of the code (v1.1140 red commit).
"""

import ast
import enum
import inspect
import sys
from pathlib import Path

import pytest

import model_routing
from model_routing import monitor as monitor_module
from model_routing import report

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
END = "; earlier versions are in CHANGELOG.md)"
USE = "; use model, task, flavor, family, pricing_basis, basis, pinned_by, policy or tag:<key>"
LEAD = "- v1.1140 `report`'s `by` refused when it is no `str` (row REPBY1, "
CLAUSE = ("v1.1140, spec, code and tests: `report`'s `by` that is no `str` is refused in the words an unknown key gets, "
          "`unknown report key None; use model, task, ...` say, where `by=None` or `by=5` ended in a bare "
          "`AttributeError` that named no argument (row REPBY1)")
LINE = ("- v1.1140 (2026-12-26): spec, code and tests (8.3, row REPBY1, SCOUT iter 1120 probe). `report` refuses a `by` "
        "that is no `str`, None, a number, a `bool` or `bytes` say, in the words an unknown `str` key gets, `unknown "
        "report key None; use model, task, ...`, the value by its `repr`, where it ended in a bare `AttributeError` or "
        "`TypeError`; every `str` key, a subclass's included, groups as before.")
KEYS = ["model", "task", "flavor", "family", "pricing_basis", "basis", "pinned_by", "policy", "tag:team"]
LONG = 10 ** 5000
RAISED = "a value of type int whose repr raised"


def _repr_or_raised(value):
    """The value's repr, or the words for one whose repr raises (review iter-1134 should-fix 1: `10**5000`'s
    raises only under a digit limit below 5,000, the default 4,300)."""
    try:
        return repr(value)
    except ValueError:
        return RAISED


def _limited():
    """True when the interpreter limits an int's conversion to str below 5,000 digits."""
    return 0 < getattr(sys, "get_int_max_str_digits", lambda: 0)() < 5000


# (id, by, the shown value): the probe's None and 5, a bool, a float, bytes, an int whose repr raises under the
# default digit limit, and a list
BAD = [("None", None, "None"), ("int", 5, "5"), ("True", True, "True"), ("False", False, "False"),
       ("float", 1.5, "1.5"), ("bytes", b"model", "b'model'"),
       ("long int", LONG, _repr_or_raised(LONG)), ("list", ["model"], "['model']")]


def rec(call_id, **extra):
    """An attempt record of one call, final and ok, as the executor writes one (8.1)."""
    out = {"ts": "2026-12-26T00:00:00Z", "call_id": call_id, "task": "judge", "flavor": "cost_effective",
           "family": "fiction", "model": "fiction/cheap", "attempt": 0, "outcome": "ok", "final": True,
           "latency_ms": 1.0, "input_tokens": 1, "output_tokens": 1, "cost_usd": 0.001, "basis": "measured",
           "tags": {"team": "a"}}
    out.update(extra)
    return out


RECORDS = [rec("c1"), rec("c2", model="fiction/strong", task="code", cost_usd=0.01, tags={"team": "b"})]


def _words(shown):
    return f"unknown report key {shown}{USE}"


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _no_dash(text):
    return not any(d in text for d in NO_DASH)


# --- the rule -------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("by, shown", [(b, s) for _, b, s in BAD], ids=[i for i, _, _ in BAD])
def test_a_by_that_is_no_str_is_refused_in_the_unknown_key_words(by, shown):
    with pytest.raises(ValueError) as caught:
        report(RECORDS, by=by)
    assert str(caught.value) == _words(shown)


@pytest.mark.parametrize("by, shown", [(b, s) for _, b, s in BAD], ids=[i for i, _, _ in BAD])
def test_it_is_refused_with_no_record_too(by, shown):
    with pytest.raises(ValueError) as caught:
        report([], by=by)
    assert str(caught.value) == _words(shown)


def test_the_probe_cases_are_no_longer_an_attribute_error():
    for by in (None, 5):
        with pytest.raises(ValueError, match=r"^unknown report key "):
            report(RECORDS, by=by)


def test_an_unknown_str_key_keeps_its_words():
    for by in ("bogus", " model", "MODEL", "", "tag:"):
        with pytest.raises(ValueError) as caught:
            report(RECORDS, by=by)
        assert str(caught.value) == _words(repr(by))


def test_the_check_comes_before_any_record_is_read():
    def records():
        raise AssertionError("a record was read")
        yield  # pragma: no cover

    with pytest.raises(ValueError) as caught:
        report(records(), by=None)
    assert str(caught.value) == _words("None")


@pytest.mark.parametrize("flag", ["shadow", "anomalies", "rate_limited", "deadline_cut", "sides"])
def test_the_flag_checks_come_first_as_before(flag):
    with pytest.raises(ValueError) as caught:
        report(RECORDS, by=None, **{flag: "yes"})
    assert str(caught.value) == f"{flag} must be True or False, got 'yes'"


def test_the_registry_check_comes_first_as_before():
    with pytest.raises(TypeError) as caught:
        report(RECORDS, by=None, registry=5)
    assert str(caught.value) == "registry must be a Registry or None, got int"


# --- a str subclass is taken ----------------------------------------------------------------------------------------

class Sub(str):
    pass


class Key(str, enum.Enum):
    MODEL = "model"
    TASK = "task"
    TEAM = "tag:team"


@pytest.mark.parametrize("by", ["model", "task", "tag:team"])
def test_a_str_subclass_groups_as_its_value(by):
    assert report(RECORDS, by=Sub(by)) == report(RECORDS, by=by)


@pytest.mark.parametrize("member", list(Key), ids=lambda m: m.name)
def test_a_str_enum_member_groups_as_its_value(member):
    assert report(RECORDS, by=member) == report(RECORDS, by=member.value)


def test_a_str_enum_member_from_the_standard_library_groups_as_its_value():
    strenum = getattr(enum, "StrEnum", None)
    if strenum is None:
        pytest.skip("enum.StrEnum is new in 3.11")
    k = strenum("K", {"MODEL": "model", "POLICY": "policy"})
    assert report(RECORDS, by=k.MODEL) == report(RECORDS, by="model")
    assert report(RECORDS, by=k.POLICY) == report(RECORDS, by="policy")


def test_an_unknown_str_subclass_value_keeps_the_str_words():
    with pytest.raises(ValueError) as caught:
        report(RECORDS, by=Sub("bogus"))
    assert str(caught.value) == _words("'bogus'")


class Unknown(str, enum.Enum):
    BOGUS = "bogus"


def test_an_unknown_str_enum_member_is_refused_by_its_repr():
    # review iter-1134 nit 6: refused in its own repr, as at v1.1139
    with pytest.raises(ValueError) as caught:
        report(RECORDS, by=Unknown.BOGUS)
    assert str(caught.value) == _words(repr(Unknown.BOGUS))
    assert repr(Unknown.BOGUS) == "<Unknown.BOGUS: 'bogus'>"


class BadRepr(str):
    def __repr__(self):
        raise RuntimeError("boom")


def test_a_subclass_whose_repr_raises_is_refused_through_the_grouper():
    # review iter-1134 should-fix 2: to v1.1139 the RuntimeError left report
    with pytest.raises(ValueError) as caught:
        report(RECORDS, by=BadRepr("bogus"))
    assert str(caught.value) == _words("a value of type BadRepr whose repr raised")


@pytest.mark.parametrize("flag, words", [
    ("anomalies", "anomalies=True groups by model or task alone, since an anomaly record holds no other key "
                   "report groups by, got by="),
    ("rate_limited", "rate_limited=True groups by task, flavor, policy or tag:<key> alone, since a throttle "
                      "record holds no other key report groups by, got by="),
    ("deadline_cut", "deadline_cut=True groups by task, flavor, policy or tag:<key> alone, since a deadline "
                      "record holds no other key report groups by, got by=")])
def test_a_subclass_whose_repr_raises_is_refused_through_a_flag(flag, words):
    by = BadRepr("family")
    with pytest.raises(ValueError) as caught:
        report(RECORDS, by=by, **{flag: True})
    assert str(caught.value) == words + "a value of type BadRepr whose repr raised"


def test_a_long_int_is_shown_as_its_repr_raised_under_the_default_limit():
    # review iter-1134 should-fix 1: the words hold under a digit limit below 5,000, digits otherwise
    with pytest.raises(ValueError) as caught:
        report(RECORDS, by=LONG)
    assert str(caught.value) == _words(_repr_or_raised(LONG))
    if _limited():
        assert str(caught.value) == _words(RAISED)


# --- every str key as before ----------------------------------------------------------------------------------------

@pytest.mark.parametrize("by", KEYS)
def test_every_key_still_gives_its_rows(by):
    rows = report(RECORDS, by=by)
    assert sum(r["calls"] for r in rows) == 2 and all(isinstance(r["group"], str) for r in rows)


def test_the_rows_by_model_are_the_records_groups():
    rows = report(RECORDS, by="model")
    assert [(r["group"], r["calls"], r["cost_usd"]) for r in rows] == [("fiction/strong", 1, 0.01),
                                                                       ("fiction/cheap", 1, 0.001)]


# --- the code and the docstring -------------------------------------------------------------------------------------

def test_the_grouper_refuses_a_by_that_is_no_str_first():
    tree = ast.parse(inspect.getsource(monitor_module._grouper))
    [fn] = tree.body
    first = fn.body[0]
    assert isinstance(first, ast.If) and ast.unparse(first.test) == "not isinstance(by, str)"
    [stmt] = first.body
    assert isinstance(stmt, ast.Raise) and "_shown(by)" in ast.unparse(stmt)
    assert monitor_module._shown is model_routing.stats._shown


def test_every_refusal_that_shows_by_shows_it_by_shown():
    # review iter-1134 should-fix 2
    for fn, count in ((monitor_module._grouper, 2), (monitor_module.report, 3)):
        src = inspect.getsource(fn)
        assert "by!r" not in src and src.count("_shown(by)") == count


def test_the_docstring_names_the_rule():
    doc = " ".join(report.__doc__.split())
    assert ("From v1.1140 (DESIGN 8.3, row REPBY1) a ``by`` that is no ``str`` raises ``ValueError`` in the words an "
            "unknown ``str`` key gets, the value shown by its ``repr``, where it ended in a bare ``AttributeError`` "
            "or ``TypeError``; a ``str`` subclass is taken, and every refusal that shows ``by`` shows it by "
            "``_shown``." in doc)  # review iter-1134 nit 4: or TypeError


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93 and "report" in model_routing.__all__


# --- the spec -------------------------------------------------------------------------------------------------------

def _block():
    lines = _lines()
    at = [i for i, x in enumerate(lines) if x.startswith(LEAD)]
    assert len(at) == 1
    at = at[0]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_follows_v1_1077s_bullet_in_8_3():
    # named test_the_block_follows_v1_1077s_bullet_and_ends_8_3 until v1.1175 (row PAIRC1), whose block follows it
    lines, at, end = _block()
    assert lines[at - 1].startswith("- v1.1077 a tag's group is the value written (row TAG2, ")
    assert lines[end].startswith("- v1.1175 `pair_results`' cost checks read a cost by `_finite_cost` (row PAIRC1, ")
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == '### 8.3 `report(records, by="model") -> list[dict]`'
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - A `str` subclass is taken, as at v1.1139", "  - Where", "  - Earlier sentences",
        "  - No major version", "  - Unchanged", "  - Code", "  - Tests (tests/test_report_by_v1_1140.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_words_the_code_gives():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    with pytest.raises(ValueError) as caught:  # review iter-1134 nit 5: no one-tuple loop
        report(RECORDS, by=None)
    assert "`" + str(caught.value) + "`" in text
    for shown in ("5", "True", "b'model'", RAISED, "a value of type <type> whose repr raised"):
        assert "`unknown report key " + shown + "; use ...`" in text
    assert "`got by=a value of type <type> whose repr raised`" in text and "4,300 digits" in text
    assert "`unknown report key 'bogus'" + USE + "`" in text
    assert "`AttributeError: 'NoneType' object has no attribute 'startswith'`" in text
    assert "`TypeError: startswith first arg must be bytes or a tuple of bytes, not str`" in text


def test_the_first_item_keeps_its_bytes():
    [item] = [x for x in _lines() if x.startswith('- `by` is `"model"`, `"task"`, `"flavor"`, `"family"`, ')]
    assert item.endswith("the keys the v1.584, v1.640 and v1.643 bullets below add; anything else raises `ValueError`")


def test_the_changelog_holds_v1_1140_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1140_and_the_status_line_leads_with_it until v1.1141 (row CI38f),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1140_and_its_clause_comes_second_in_the_status_line until v1.1144 (row EST1),
    # whose clause made v1.1140's the line's last, and
    # test_the_changelog_holds_v1_1140_and_its_clause_ends_the_status_line until v1.1145 (row EST1a),
    # whose clause pushed v1.1140's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-65] == LINE
    assert line[-66].startswith("- v1.1139 (2026-12-26): ")
    assert line[-64].startswith("- v1.1141 (2026-12-26): ")  # from v1.1141 (row CI38f)
    assert line[-63].startswith("- v1.1142 (2026-12-26): ")  # from v1.1142 (row CI38g)
    assert line[-62].startswith("- v1.1143 (2026-12-27): ")  # from v1.1143 (row OUTC1)
    assert line[-61].startswith("- v1.1144 (2026-12-27): ")  # from v1.1144 (row EST1)
    assert line[-60].startswith("- v1.1145 (2026-12-27): ")  # from v1.1145 (row EST1a)
    assert line[-59].startswith("- v1.1146 (2026-12-27): ")  # from v1.1146 (row SPLIT1)
    assert line[-58].startswith("- v1.1147 (2026-12-27): ")  # from v1.1147 (row CI38h)
    assert line[-57].startswith("- v1.1148 (2026-12-27): ")  # from v1.1148 (row CI38i)
    assert line[-56].startswith("- v1.1149 (2026-12-27): ")  # from v1.1149 (row SPLIT1a)
    assert line[-55].startswith("- v1.1150 (2026-12-27): ")  # from v1.1150 (row TASK5)
    assert line[-54].startswith("- v1.1151 (2026-12-28): ")  # from v1.1151 (row TASK5a)
    assert line[-53].startswith("- v1.1152 (2026-12-29): ")  # from v1.1152 (row RW2)
    assert line[-52].startswith("- v1.1153 (2026-12-29): ")  # from v1.1153 (row RW2a)
    assert line[-51].startswith("- v1.1154 (2026-12-29): ")  # from v1.1154 (row RW2b)
    assert line[-50].startswith("- v1.1155 (2026-12-29): ")  # from v1.1155 (row TIER1)
    assert line[-49].startswith("- v1.1156 (2026-12-29): ")  # from v1.1156 (row TASKTOK1)
    assert line[-48].startswith("- v1.1157 (2026-12-29): ")  # from v1.1157 (row DELEV1)
    assert line[-47].startswith("- v1.1158 (2026-12-29): ")  # from v1.1158 (row WIL1)
    assert line[-46].startswith("- v1.1159 (2026-12-29): ")  # from v1.1159 (row OUTC2)
    assert line[-45].startswith("- v1.1160 (2026-12-29): ")  # from v1.1160 (row EVTOK1)
    assert line[-44].startswith("- v1.1161 (2026-12-29): ")  # from v1.1161 (row STCNT1)
    assert line[-43].startswith("- v1.1162 (2026-12-29): ")  # from v1.1162 (row STCNT2)
    assert line[-42].startswith("- v1.1163 (2026-12-29): ")  # from v1.1163 (row STCNT3)
    assert line[-41].startswith("- v1.1164 (2026-12-29): ")  # from v1.1164 (row STTOK1)
    assert line[-40].startswith("- v1.1165 (2026-12-29): ")  # from v1.1165 (row STTOK2)
    assert line[-39].startswith("- v1.1166 (2026-12-29): ")  # from v1.1166 (row CALTOK1)
    assert line[-38].startswith("- v1.1167 (2026-12-29): ")  # from v1.1167 (row DELOVF1)
    assert line[-37].startswith("- v1.1168 (2026-12-29): ")  # from v1.1168 (row BRFST1)
    assert line[-36].startswith("- v1.1169 (2026-12-29): ")  # from v1.1169 (row PRTDIG1)
    assert line[-35].startswith("- v1.1170 (2026-12-30): ")  # from v1.1170 (row WFOVF1)
    assert line[-34].startswith("- v1.1171 (2026-12-30): ")  # from v1.1171 (row PROCOVF1)
    assert line[-33].startswith("- v1.1172 (2026-12-30): ")  # from v1.1172 (row DELOVF2)
    assert line[-32].startswith("- v1.1173 (2026-12-30): ")  # from v1.1173 (row DELOVF3)
    assert line[-31].startswith("- v1.1174 (2026-12-30): ")  # from v1.1174 (row DELOVF4)
    assert line[-30].startswith("- v1.1175 (2026-12-30): ")  # from v1.1175 (row PAIRC1)
    assert line[-29].startswith("- v1.1176 (2026-12-30): ")  # from v1.1176 (row EST2)
    assert line[-28].startswith("- v1.1177 (2026-12-30): ")  # from v1.1177 (row OVF1)
    assert line[-27].startswith("- v1.1178 (2026-12-30): ")  # from v1.1178 (row SHOWN2)
    assert line[-26].startswith("- v1.1179 (2026-12-31): ")  # from v1.1179 (row SHOWN3)
    assert line[-25].startswith("- v1.1180 (2026-12-31): ")  # from v1.1180 (row SHOWN4)
    assert line[-24].startswith("- v1.1181 (2026-12-31): ")  # from v1.1181 (row SHOWN11)
    assert line[-23].startswith("- v1.1182 (2026-12-31): ")  # from v1.1182 (row SHOWN12)
    assert line[-22].startswith("- v1.1183 (2026-12-31): ")  # from v1.1183 (row SHOWN13)
    assert line[-21].startswith("- v1.1184 (2026-12-31): ")  # from v1.1184 (row RW3)
    assert line[-20].startswith("- v1.1185 (2026-12-31): ")  # from v1.1185 (row COMPTOK1)
    assert line[-19].startswith("- v1.1186 (2026-12-31): ")  # from v1.1186 (row PAIRTOK1)
    assert line[-18].startswith("- v1.1187 (2026-12-31): ")  # from v1.1187 (row COMPTOK2)
    assert line[-17].startswith("- v1.1188 (2027-01-01): ")  # from v1.1188 (row PAIRTOK4)
    assert line[-16].startswith("- v1.1189 (2027-01-01): ")  # from v1.1189 (row PROV1)
    assert line[-15].startswith("- v1.1190 (2027-01-01): ")  # from v1.1190 (row IDX1)
    assert line[-14].startswith("- v1.1191 (2027-01-01): ")  # from v1.1191 (row IDX2)
    assert line[-13].startswith("- v1.1192 (2027-01-01): ")  # from v1.1192 (row IDX3)
    assert line[-12].startswith("- v1.1193 (2027-01-01): ")  # from v1.1193 (row REG2)
    assert line[-11].startswith("- v1.1194 (2027-01-01): ")  # from v1.1194 (row EXCL2)
    assert line[-10].startswith("- v1.1195 (2027-01-01): ")  # from v1.1195 (row RL1)
    assert line[-9].startswith("- v1.1196 (2027-01-01): ")  # from v1.1196 (row WFSTEP1)
    assert line[-8].startswith("- v1.1197 (2027-01-01): ")  # from v1.1197 (row PROMEX1)
    assert line[-7].startswith("- v1.1198 (2027-01-02): ")  # from v1.1198 (row PROMCOMB1)
    assert line[-6].startswith("- v1.1199 (2027-01-02): ")  # from v1.1199 (row RL2)
    assert line[-5].startswith("- v1.1200 (2027-01-02): ")  # from v1.1200 (row STATSKEY1)
    assert line[-4].startswith("- v1.1201 (2027-01-02): ")  # from v1.1201 (row SESS4)
    assert line[-3].startswith("- v1.1202 (2027-01-02): ")  # from v1.1202 (row REG4)
    assert line[-2].startswith("- v1.1203 (2027-01-02): ")  # from v1.1203 (row CAL2)
    assert line[-1].startswith("- v1.1204 (2027-01-02): ")  # from v1.1204 (row CL1)
    assert sum(x.startswith("- v1.1140 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row CI38f); v1.1140, " not in status and CLAUSE not in status  # from v1.1145 (row EST1a), whose clause pushed v1.1140's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row TASK3)" not in status and "; v1.1135, " not in status  # from v1.1204 (row CL1)
    assert "; v1.1136, " not in status and "(row TASK4)" not in status  # from v1.1141 (row CI38f)
    assert "; v1.1137, " not in status and "(row JSON6)" not in status  # from v1.1142 (row CI38g)
    assert "; v1.1138, " not in status and "(row BUDF1)" not in status  # from v1.1143 (row OUTC1)
    assert "; v1.1139, " not in status and "(row ITEMS1)" not in status  # from v1.1144 (row EST1)
    assert "; v1.1140, " not in status and "(row REPBY1)" not in status  # from v1.1145 (row EST1a)
    assert "; v1.1141, " not in status and "(row CI38f)" not in status  # from v1.1146 (row SPLIT1)
    assert "; v1.1142, " not in status and "(row CI38g)" not in status  # from v1.1147 (row CI38h)
    assert "; v1.1143, " not in status and "(row OUTC1)" not in status  # from v1.1148 (row CI38i)
    assert "; v1.1144, " not in status and "(row EST1)" not in status  # from v1.1149 (row SPLIT1a)
    assert "; v1.1145, " not in status and "(row EST1a)" not in status  # from v1.1150 (row TASK5)
    assert "; v1.1146, " not in status and "(row SPLIT1)" not in status  # from v1.1151 (row TASK5a)
    assert "; v1.1147, " not in status and "(row CI38h)" not in status  # from v1.1152 (row RW2)
    assert "; v1.1148, " not in status and "(row CI38i)" not in status  # from v1.1153 (row RW2a)
    assert "; v1.1149, " not in status and "(row SPLIT1a)" not in status  # from v1.1154 (row RW2b)
    assert "; v1.1150, " not in status and "(row TASK5)" not in status  # from v1.1155 (row TIER1)
    assert "; v1.1151, " not in status and "(row TASK5a)" not in status  # from v1.1156 (row TASKTOK1)
    assert "; v1.1152, " not in status and "(row RW2)" not in status  # from v1.1157 (row DELEV1)
    assert "; v1.1153, " not in status and "(row RW2a)" not in status  # from v1.1158 (row WIL1)
    assert "; v1.1154, " not in status and "(row RW2b)" not in status  # from v1.1159 (row OUTC2)
    assert "; v1.1155, " not in status and "(row TIER1)" not in status  # from v1.1160 (row EVTOK1)
    assert "; v1.1156, " not in status and "(row TASKTOK1)" not in status  # from v1.1161 (row STCNT1)
    assert "; v1.1157, " not in status and "(row DELEV1)" not in status  # from v1.1162 (row STCNT2)
    assert "; v1.1158, " not in status and "(row WIL1)" not in status  # from v1.1163 (row STCNT3)
    assert "; v1.1159, " not in status and "(row OUTC2)" not in status  # from v1.1164 (row STTOK1)
    assert "; v1.1160, " not in status and "(row EVTOK1)" not in status  # from v1.1165 (row STTOK2)
    assert "; v1.1161, " not in status and "(row STCNT1)" not in status  # from v1.1166 (row CALTOK1)
    assert "; v1.1162, " not in status and "(row STCNT2)" not in status  # from v1.1167 (row DELOVF1)
    assert "; v1.1163, " not in status and "(row STCNT3)" not in status  # from v1.1168 (row BRFST1)
    assert "; v1.1164, " not in status and "(row STTOK1)" not in status  # from v1.1169 (row PRTDIG1)
    assert "; v1.1165, " not in status and "(row STTOK2)" not in status  # from v1.1170 (row WFOVF1)
    assert "; v1.1166, " not in status and "(row CALTOK1)" not in status  # from v1.1171 (row PROCOVF1)
    assert "; v1.1167, " not in status and "(row DELOVF1)" not in status  # from v1.1172 (row DELOVF2)
    assert "; v1.1168, " not in status and "(row BRFST1)" not in status  # from v1.1173 (row DELOVF3)
    assert "; v1.1169, " not in status and "(row PRTDIG1)" not in status  # from v1.1174 (row DELOVF4)
    assert "; v1.1170, " not in status and "(row WFOVF1)" not in status  # from v1.1175 (row PAIRC1)
    assert "; v1.1171, " not in status and "(row PROCOVF1)" not in status  # from v1.1176 (row EST2)
    assert "; v1.1172, " not in status and "(row DELOVF2)" not in status  # from v1.1177 (row OVF1)
    assert "; v1.1173, " not in status and "(row DELOVF3)" not in status  # from v1.1178 (row SHOWN2)
    assert "; v1.1174, " not in status and "(row DELOVF4)" not in status  # from v1.1179 (row SHOWN3)
    assert "; v1.1175, " not in status and "(row PAIRC1)" not in status  # from v1.1180 (row SHOWN4)
    assert "; v1.1176, " not in status and "(row EST2)" not in status  # from v1.1181 (row SHOWN11)
    assert "; v1.1177, " not in status and "(row OVF1)" not in status  # from v1.1182 (row SHOWN12)
    assert "; v1.1178, " not in status and "(row SHOWN2)" not in status  # from v1.1183 (row SHOWN13)
    assert "; v1.1179, " not in status and "(row SHOWN3)" not in status  # from v1.1184 (row RW3)
    assert "; v1.1180, " not in status and "(row SHOWN4)" not in status  # from v1.1185 (row COMPTOK1)
    assert "; v1.1181, " not in status and "(row SHOWN11)" not in status  # from v1.1186 (row PAIRTOK1)
    assert "; v1.1182, " not in status and "(row SHOWN12)" not in status  # from v1.1187 (row COMPTOK2)
    assert "; v1.1183, " not in status and "(row SHOWN13)" not in status  # from v1.1188 (row PAIRTOK4)
    assert "; v1.1184, " not in status and "(row RW3)" not in status  # from v1.1189 (row PROV1)
    assert "; v1.1185, " not in status and "(row COMPTOK1)" not in status  # from v1.1190 (row IDX1)
    assert "; v1.1186, " not in status and "(row PAIRTOK1)" not in status  # from v1.1191 (row IDX2)
    assert "; v1.1187, " not in status and "(row COMPTOK2)" not in status  # from v1.1192 (row IDX3)
    assert "; v1.1188, " not in status and "(row PAIRTOK4)" not in status  # from v1.1193 (row REG2)
    assert "; v1.1189, " not in status and "(row PROV1)" not in status  # from v1.1194 (row EXCL2)
    assert "; v1.1190, " not in status and "(row IDX1)" not in status  # from v1.1195 (row RL1)
    assert "; v1.1191, " not in status and "(row IDX2)" not in status  # from v1.1196 (row WFSTEP1)
    assert "; v1.1192, " not in status and "(row IDX3)" not in status  # from v1.1197 (row PROMEX1)
    assert "; v1.1193, " not in status and "(row REG2)" not in status  # from v1.1198 (row PROMCOMB1)
    assert "; v1.1194, " not in status and "(row EXCL2)" not in status  # from v1.1199 (row RL2)
    assert "; v1.1195, " not in status and "(row RL1)" not in status  # from v1.1200 (row STATSKEY1)
    assert "; v1.1196, " not in status and "(row WFSTEP1)" not in status  # from v1.1201 (row SESS4)
    assert "; v1.1197, " not in status and "(row PROMEX1)" not in status  # from v1.1202 (row REG4)
    assert "; v1.1198, " not in status and "(row PROMCOMB1)" not in status  # from v1.1203 (row CAL2)
    assert "; v1.1199, " not in status and "(row RL2)" not in status  # from v1.1204 (row CL1)
    assert status.count("; v1.") == 4 and _no_dash(status) and len(status.encode("utf-8")) <= 6000
