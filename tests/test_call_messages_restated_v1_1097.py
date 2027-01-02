"""DESIGN 7 v1.1097 (row MSG1d, review iter-1059 nit 1): v1.1076's Taken item, restated in place, says where a skip
is noted: on a later entry's attempt record, a rate limiter's also on a closing `RateLimited` and its throttle record
(8.1 v1.814) and a health rule's on a closing `AllModelsFailed` (v1.836). A `.call` or a hand-off given no `harness`
whose every route entry is skipped reaches no provider, so a `types.MappingProxyType` message raises no `TypeError`
there and the call ends as with a `dict`, as at v1.1075; and a health rule's skip in a call that ends on a
`RateLimited` is on no record and on neither exception. From v1.1103 (row HEALTH3) that skip is on the `RateLimited`
and its throttle record, which the tests here pin (DESIGN 7 v1.1103), and the Taken item says so in place.

No function, message or output changes: to v1.1102 each test here passed on v1.1096's model_routing/ but the docs
tests, which pin this version's words (the iter 1078 probe ran the same calls on v1.1075's model_routing/ with the
same results); from v1.1103 the mixed-order test and the `.health_moves` checks need v1.1103's code (row HEALTH3c,
review iter-1085 nit 4).
"""

from pathlib import Path
from types import MappingProxyType

import pytest

from model_routing import AllModelsFailed, RateLimited, RateLimiter
from test_call_messages_restated_v1_1079 import LEAD, _block, _no_dash
from test_call_messages_restated_v1_1081 import PROXY_WORDS, _executor
from test_call_messages_v1_1076 import MSG
from test_delegated_rate_limits import _decision, _router

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
# the route of task "o" is f/a then f/b, for a `.call` and for the hand-off `_decision` builds
LIMITED = {"limiter": ("f/a", "f/b"), "health": (), "health+limiter": ("f/b",), "limiter+health": ("f/a",)}
OPEN = {"limiter": (), "health": ("f/a", "f/b"), "health+limiter": ("f/a",), "limiter+health": ("f/b",)}


def _move(model):
    return {"entry": model, "model": model, "limit": "rpm_limit", "batch": False}


def _skipped(case):
    """An executor on `OpenAICompatibleProvider` whose every route entry is skipped: each of ``LIMITED[case]`` has
    used its one request a minute, each of ``OPEN[case]`` is open after one error."""
    extra = {}
    if LIMITED[case]:
        extra["rate_limiter"] = RateLimiter({m: {"rpm_limit": 1} for m in LIMITED[case]}, clock=lambda: 0.0)
    if OPEN[case]:
        extra.update(open_after_errors=1, open_for_s=60.0)
    ex, opened, monitor = _executor(_router(), fail=OPEN[case], **extra)
    for model in ("f/a", "f/b"):  # the warm-ups, one pinned call each
        if model in OPEN[case]:
            with pytest.raises(AllModelsFailed):
                ex.call("o", [dict(MSG)], pin_route=model, pinned_by="test", allow_below_bar=True)
        else:
            assert ex.call("o", [dict(MSG)], pin_route=model, pinned_by="test", allow_below_bar=True).model == model
    assert opened == ["f/a", "f/b"]
    opened.clear()
    monitor.records.clear()
    return ex, opened, monitor


def _run(ex, entry, kind):
    message = dict(MSG) if kind == "dict" else MappingProxyType(MSG)
    if entry == "call":
        return ex.call("o", [message])
    return ex.call_delegated(_decision(ex), [message])


ENTRIES = pytest.mark.parametrize("entry", ["call", "call_delegated"])
KINDS = pytest.mark.parametrize("kind", ["dict", "proxy"])


@KINDS
@ENTRIES
def test_a_route_the_rate_limiter_skips_whole_ends_on_its_rate_limited_and_one_throttle_record(entry, kind):
    ex, opened, monitor = _skipped("limiter")
    with pytest.raises(RateLimited) as raised:
        _run(ex, entry, kind)
    exc = raised.value
    assert type(exc) is RateLimited and str(exc) == "'f/b' would pass the rpm_limit: 1 used of 1.0 in the window"
    assert exc.attempts == () and [dict(m) for m in exc.throttle_moves] == [_move("f/a"), _move("f/b")]
    assert exc.health_moves == ()  # no attribute to v1.1102; the class's `()` from v1.1103 (row HEALTH3)
    assert opened == []  # no request, so a mapping that is no `dict` raises no `TypeError`
    [record] = monitor.records  # the throttle record (8.1 v1.814), the call's only one
    assert (record["throttle_event"], record["attempts"]) == ("refused", 0)
    assert record["throttle_moves"] == [_move("f/a"), _move("f/b")]
    assert "model" not in record and "outcome" not in record and "health_moves" not in record


@KINDS
@ENTRIES
def test_a_route_the_health_rule_skips_whole_ends_on_all_models_failed_with_no_record(entry, kind):
    ex, opened, monitor = _skipped("health")
    with pytest.raises(AllModelsFailed) as raised:
        _run(ex, entry, kind)
    exc = raised.value
    assert type(exc) is AllModelsFailed and str(exc) == "all 0 routed models failed for task 'o'; 2 skipped while open"
    assert exc.attempts == ()
    assert [dict(m) for m in exc.health_moves] == [{"entry": m, "model": m, "until": 60.0} for m in ("f/a", "f/b")]
    assert (opened, monitor.records) == ([], [])


@pytest.mark.parametrize("case, refused", [("health+limiter", "f/b"), ("limiter+health", "f/a")])
@KINDS
@ENTRIES
def test_in_a_route_skipped_whole_a_health_skip_beside_a_refusal_is_on_the_rate_limited_and_its_record(entry, kind,
                                                                                                      case, refused):
    # named test_in_a_route_skipped_whole_a_health_skip_beside_a_refusal_is_on_no_record_and_on_neither_exception
    # until v1.1103 (row HEALTH3), from which the RateLimited and its throttle record carry the skip
    ex, opened, monitor = _skipped(case)
    with pytest.raises(RateLimited) as raised:
        _run(ex, entry, kind)
    exc = raised.value
    assert type(exc) is RateLimited and str(exc) == f"'{refused}' would pass the rpm_limit: 1 used of 1.0 in the window"
    assert exc.attempts == () and [dict(m) for m in exc.throttle_moves] == [_move(refused)]
    skipped = ({"f/a", "f/b"} - {refused}).pop()
    assert [dict(m) for m in exc.health_moves] == [{"entry": skipped, "model": skipped, "until": 60.0}]
    assert opened == []
    [record] = monitor.records
    assert (record["throttle_event"], record["throttle_moves"]) == ("refused", [_move(refused)])
    assert record["health_moves"] == [{"entry": skipped, "model": skipped, "until": 60.0}]  # from v1.1103
    # to v1.1102 the skip was nowhere; the refusal's own moves and message still name only the refused entry
    assert skipped not in repr(exc.throttle_moves) and skipped not in str(exc)


@ENTRIES
def test_with_no_entry_skipped_the_same_proxy_raises_the_providers_type_error(entry):
    # the control (review iter-1078 nit 5): the same executor and route with no warm-up, so f/a is reached
    ex, opened, monitor = _executor(_router())
    with pytest.raises(TypeError) as raised:
        _run(ex, entry, "proxy")
    assert type(raised.value) is TypeError and str(raised.value) == PROXY_WORDS
    assert (opened, monitor.records) == ([], [])  # raised before the request is sent, no record, no fallback
    assert _run(ex, entry, "dict").model == "f/a" and opened == ["f/a"]


# --- docs -----------------------------------------------------------------------------------------------------

TAKEN = ("an entry before it that a rate limiter or a health rule skipped leaves no record either, since a skip is "
         "noted only on a later entry's attempt record, a rate limiter's also on a closing `RateLimited` and its "
         "throttle record (8.1 v1.814) and a health rule's on a closing `AllModelsFailed` (v1.836) and, from v1.1103, "
         "a closing `RateLimited` and its throttle record, none of which that call reaches, while one a downgrade "
         "budget refused keeps its `refused` record, and a workflow's earlier steps keep their calls and records, as "
         "when a later step's check refuses (Checks). A `.call` or a hand-off given no `harness` whose every route "
         "entry a rate limiter refuses or a health rule skips reaches no provider, so a mapping that is no `dict` "
         "raises no `TypeError` there and the call ends as with a `dict`, as at v1.1075: on the last refusal's "
         "`RateLimited` once the rate limiter refused an entry, its `.throttle_moves` and its one throttle record "
         "naming each entry the limiter refused and, from v1.1103, its `.health_moves` and that record's "
         "`health_moves` each entry the health rule skipped, else on `AllModelsFailed`, its `.health_moves` naming "
         "each entry the health rule skipped, with no record, so in such a call a health rule's skip beside a refusal "
         "is on that `RateLimited` and its throttle record; a caller on that provider passes each message as a `dict` "
         "(")
TAKEN_MARK = ("and \"each with no record of that call\"; restated at v1.1097, row MSG1d, review iter-1059 nit 1, where "
              "it said \"since such a skip is noted only in a later entry's record\", which a call whose last entry "
              "is skipped does not keep; restated at v1.1103, row HEALTH3, where it said such a skip is on no record "
              "and on neither exception).")  # from v1.1103 (row HEALTH3)
TESTS_TAIL = ("; from v1.1097 (row MSG1d, review iter-1059 nit 1) tests/test_call_messages_restated_v1_1097.py: a "
              "`.call` and a hand-off given no `harness` on `OpenAICompatibleProvider` whose every route entry a rate "
              "limiter, a health rule or both skip, a `types.MappingProxyType` message beside its `dict` twin, each "
              "with no request, and with no entry skipped the proxy's `TypeError`: the `RateLimited` and its one "
              "throttle record naming each entry the limiter refused, the `AllModelsFailed` naming each health skip "
              "with no record, and a health skip before or after the last refusal on neither; the restated Taken "
              "item, the CHANGELOG line and the Status line.")
DESC = ("DESIGN 7 v1.1076's Taken item says a skip is noted only on a later entry's attempt record, a rate limiter's "
        "also on a closing `RateLimited` and its throttle record and a health rule's on a closing `AllModelsFailed`, "
        "and that a `.call` or a hand-off given no harness whose every route entry is skipped reaches no provider, so "
        "a mapping that is no `dict` raises nothing there, and new tests pin each")
LINE = ("- v1.1097 (2026-12-23): docs and tests (7, row MSG1d, review iter-1059 nit 1). " + DESC
        + ". No function, message or output changes.")
CLAUSE = ("v1.1097, docs and tests: DESIGN 7 v1.1076's Taken item says a skip is noted on a later entry's attempt "
          "record, a rate limiter's also on a closing `RateLimited` and its throttle record and a health rule's on a "
          "closing `AllModelsFailed`, and that a `.call` or a hand-off given no harness whose every route entry is "
          "skipped reaches no provider, so a mapping that is no `dict` raises nothing there, and its tests pin each "
          "(row MSG1d)")


def test_the_taken_item_says_where_a_skip_is_noted_and_what_a_route_skipped_whole_ends_on():
    block = _block()
    assert block[0].startswith(LEAD)
    taken = block[3]
    assert taken.startswith("  - Taken, left to the provider or harness: ") and taken.count(TAKEN) == 1
    assert taken.endswith(TAKEN_MARK)
    # the quoted words are gone from before the marks, and the mark's restated sentence sits after v1.1081's
    old = "since such a skip is noted only in a later entry's record"
    assert old not in taken[:taken.index("(restated at v1.1079")] and taken.count(old) == 1
    assert taken.index("restated at v1.1081, row MSG1c, ") < taken.index("; restated at v1.1097, row MSG1d, ")
    assert _no_dash(taken) and len(taken.encode("utf-8")) <= 6000


def test_the_tests_item_names_this_file_after_v1_1081s_and_v1_1077s_bullet_still_follows_the_block():
    block = _block()
    assert block[6].startswith("  - Tests (tests/test_call_messages_v1_1076.py): ") and block[6].endswith(TESTS_TAIL)
    assert block[6].count("; from v1.1081 (row MSG1c, review iter-1058 nits 1 to 5) ") == 1
    assert block[6].index("; from v1.1081 (row MSG1c, ") < block[6].index(TESTS_TAIL)
    assert block[7].startswith("- v1.1077 a plain call's own hand-off tags (row TAG2, SCOUT iter 1050 probe; ")
    assert all(_no_dash(x) for x in block)
    assert sum(x.count("restated at v1.1097, row MSG1d, review iter-1059 nit 1") for x in block) == 1


def test_the_changelog_holds_v1_1097_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1097_and_the_status_line_leads_with_it until v1.1098 (row CAL3c),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1097_and_its_clause_comes_second_in_the_status_line until v1.1101 (row CAL3d),
    # whose clause made v1.1097's the line's last, and
    # test_the_changelog_holds_v1_1097_and_its_clause_ends_the_status_line until v1.1102 (row STKEY1a),
    # whose clause pushed v1.1097's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-108] == LINE
    assert line[-109].startswith("- v1.1096 (2026-12-23): ")
    assert line[-107].startswith("- v1.1098 (2026-12-23): ")  # from v1.1098 (row CAL3c)
    assert line[-106].startswith("- v1.1099 (2026-12-23): ")  # from v1.1099 (row FAMEX1)
    assert line[-105].startswith("- v1.1100 (2026-12-23): ")  # from v1.1100 (row FAM1)
    assert line[-104].startswith("- v1.1101 (2026-12-23): ")  # from v1.1101 (row CAL3d)
    assert line[-103].startswith("- v1.1102 (2026-12-23): ")  # from v1.1102 (row STKEY1a)
    assert line[-102].startswith("- v1.1103 (2026-12-24): ")  # from v1.1103 (row HEALTH3)
    assert line[-101].startswith("- v1.1104 (2026-12-24): ")  # from v1.1104 (row HEALTH3c)
    assert line[-100].startswith("- v1.1105 (2026-12-24): ")  # from v1.1105 (row HEALTH3d)
    assert line[-99].startswith("- v1.1106 (2026-12-24): ")  # from v1.1106 (row TASKN1)
    assert line[-98].startswith("- v1.1107 (2026-12-24): ")  # from v1.1107 (row CI38a)
    assert line[-97].startswith("- v1.1108 (2026-12-25): ")  # from v1.1108 (row BUD1)
    assert line[-96].startswith("- v1.1109 (2026-12-25): ")  # from v1.1109 (row BUD2)
    assert line[-95].startswith("- v1.1110 (2026-12-25): ")  # from v1.1110 (row TASKN2)
    assert line[-94].startswith("- v1.1111 (2026-12-25): ")  # from v1.1111 (row TASKN3)
    assert line[-93].startswith("- v1.1112 (2026-12-25): ")  # from v1.1112 (row TASKN2a)
    assert line[-92].startswith("- v1.1113 (2026-12-25): ")  # from v1.1113 (row HEALTH3f)
    assert line[-91].startswith("- v1.1114 (2026-12-25): ")  # from v1.1114 (row SLICE1)
    assert line[-90].startswith("- v1.1115 (2026-12-25): ")  # from v1.1115 (row SLICE2)
    assert line[-89].startswith("- v1.1116 (2026-12-25): ")  # from v1.1116 (row CI38c)
    assert line[-88].startswith("- v1.1117 (2026-12-25): ")  # from v1.1117 (row SLICE3)
    assert line[-87].startswith("- v1.1118 (2026-12-25): ")  # from v1.1118 (row SLICE4)
    assert line[-86].startswith("- v1.1119 (2026-12-25): ")  # from v1.1119 (row SCOPE2)
    assert line[-85].startswith("- v1.1120 (2026-12-25): ")  # from v1.1120 (row HEALTH4)
    assert line[-84].startswith("- v1.1121 (2026-12-25): ")  # from v1.1121 (row FAM1b)
    assert line[-83].startswith("- v1.1122 (2026-12-25): ")  # from v1.1122 (row POL3)
    assert line[-82].startswith("- v1.1123 (2026-12-25): ")  # from v1.1123 (row SHADOW1)
    assert line[-81].startswith("- v1.1124 (2026-12-25): ")  # from v1.1124 (row WF1)
    assert line[-80].startswith("- v1.1125 (2026-12-25): ")  # from v1.1125 (row PRIOR2)
    assert line[-79].startswith("- v1.1126 (2026-12-26): ")  # from v1.1126 (row PRIOR1)
    assert line[-78].startswith("- v1.1127 (2026-12-26): ")  # from v1.1127 (row CASC1)
    assert line[-77].startswith("- v1.1128 (2026-12-26): ")  # from v1.1128 (row SCOPE3)
    assert line[-76].startswith("- v1.1129 (2026-12-26): ")  # from v1.1129 (row CI38d)
    assert line[-75].startswith("- v1.1130 (2026-12-26): ")  # from v1.1130 (row CI38e)
    assert line[-74].startswith("- v1.1131 (2026-12-26): ")  # from v1.1131 (row BUD3)
    assert line[-73].startswith("- v1.1132 (2026-12-26): ")  # from v1.1132 (row STKEY2)
    assert line[-72].startswith("- v1.1133 (2026-12-26): ")  # from v1.1133 (row STKEY3)
    assert line[-71].startswith("- v1.1134 (2026-12-26): ")  # from v1.1134 (row BUD4)
    assert line[-70].startswith("- v1.1135 (2026-12-26): ")  # from v1.1135 (row TASK3)
    assert line[-69].startswith("- v1.1136 (2026-12-26): ")  # from v1.1136 (row TASK4)
    assert line[-68].startswith("- v1.1137 (2026-12-26): ")  # from v1.1137 (row JSON6)
    assert line[-67].startswith("- v1.1138 (2026-12-26): ")  # from v1.1138 (row BUDF1)
    assert line[-66].startswith("- v1.1139 (2026-12-26): ")  # from v1.1139 (row ITEMS1)
    assert line[-65].startswith("- v1.1140 (2026-12-26): ")  # from v1.1140 (row REPBY1)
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
    assert sum(x.startswith("- v1.1097 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row CAL3c); v1.1097, " not in status and CLAUSE not in status  # from v1.1102 (row STKEY1a), whose clause pushed v1.1097's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row JSONV1)" not in status and "; v1.1092, " not in status  # from v1.1204 (row CL1)
    assert "; v1.1093, " not in status and "(row JSONV1a)" not in status  # from v1.1098 (row CAL3c)
    assert "; v1.1094, " not in status and "(row JSONV1b)" not in status  # from v1.1099 (row FAMEX1)
    assert "; v1.1095, " not in status and "(row STKEY1)" not in status  # from v1.1100 (row FAM1)
    assert "; v1.1096, " not in status and "(row EXEC3b)" not in status  # from v1.1101 (row CAL3d)
    assert "; v1.1097, " not in status and "(row MSG1d)" not in status  # from v1.1102 (row STKEY1a)
    assert "; v1.1098, " not in status and "(row CAL3c)" not in status  # from v1.1103 (row HEALTH3)
    assert "; v1.1099, " not in status and "(row FAMEX1)" not in status  # from v1.1104 (row HEALTH3c)
    assert "; v1.1100, " not in status and "(row FAM1)" not in status  # from v1.1105 (row HEALTH3d)
    assert "; v1.1101, " not in status and "(row CAL3d)" not in status  # from v1.1106 (row TASKN1)
    assert "; v1.1102, " not in status and "(row STKEY1a)" not in status  # from v1.1107 (row CI38a)
    assert "; v1.1103, " not in status and "(row HEALTH3)" not in status  # from v1.1108 (row BUD1)
    assert "; v1.1104, " not in status and "(row HEALTH3c)" not in status  # from v1.1109 (row BUD2)
    assert "; v1.1105, " not in status and "(row HEALTH3d)" not in status  # from v1.1110 (row TASKN2)
    assert "; v1.1106, " not in status and "(row TASKN1)" not in status  # from v1.1111 (row TASKN3)
    assert "; v1.1107, " not in status and "(row CI38a)" not in status  # from v1.1112 (row TASKN2a)
    assert "; v1.1108, " not in status and "(row BUD1)" not in status  # from v1.1113 (row HEALTH3f)
    assert "; v1.1109, " not in status and "(row BUD2)" not in status  # from v1.1114 (row SLICE1)
    assert "; v1.1110, " not in status and "(row TASKN2)" not in status  # from v1.1115 (row SLICE2)
    assert "; v1.1111, " not in status and "(row TASKN3)" not in status  # from v1.1116 (row CI38c)
    assert "; v1.1112, " not in status and "(row TASKN2a)" not in status  # from v1.1117 (row SLICE3)
    assert "; v1.1113, " not in status and "(row HEALTH3f)" not in status  # from v1.1118 (row SLICE4)
    assert "; v1.1114, " not in status and "(row SLICE1)" not in status  # from v1.1119 (row SCOPE2)
    assert "; v1.1115, " not in status and "(row SLICE2)" not in status  # from v1.1120 (row HEALTH4)
    assert "; v1.1116, " not in status and "(row CI38c)" not in status  # from v1.1121 (row FAM1b)
    assert "; v1.1117, " not in status and "(row SLICE3)" not in status  # from v1.1122 (row POL3)
    assert "; v1.1118, " not in status and "(row SLICE4)" not in status  # from v1.1123 (row SHADOW1)
    assert "; v1.1119, " not in status and "(row SCOPE2)" not in status  # from v1.1124 (row WF1)
    assert "; v1.1120, " not in status and "(row HEALTH4)" not in status  # from v1.1125 (row PRIOR2)
    assert "; v1.1121, " not in status and "(row FAM1b)" not in status  # from v1.1126 (row PRIOR1)
    assert "; v1.1122, " not in status and "(row POL3)" not in status  # from v1.1127 (row CASC1)
    assert "; v1.1123, " not in status and "(row SHADOW1)" not in status  # from v1.1128 (row SCOPE3)
    assert "; v1.1124, " not in status and "(row WF1)" not in status  # from v1.1129 (row CI38d)
    assert "; v1.1125, " not in status and "(row PRIOR2)" not in status  # from v1.1130 (row CI38e)
    assert "; v1.1126, " not in status and "(row PRIOR1)" not in status  # from v1.1131 (row BUD3)
    assert "; v1.1127, " not in status and "(row CASC1)" not in status  # from v1.1132 (row STKEY2)
    assert "; v1.1128, " not in status and "(row SCOPE3)" not in status  # from v1.1133 (row STKEY3)
    assert "; v1.1129, " not in status and "(row CI38d)" not in status  # from v1.1134 (row BUD4)
    assert "; v1.1130, " not in status and "(row CI38e)" not in status  # from v1.1135 (row TASK3)
    assert "; v1.1131, " not in status and "(row BUD3)" not in status  # from v1.1136 (row TASK4)
    assert "; v1.1132, " not in status and "(row STKEY2)" not in status  # from v1.1137 (row JSON6)
    assert "; v1.1133, " not in status and "(row STKEY3)" not in status  # from v1.1138 (row BUDF1)
    assert "; v1.1134, " not in status and "(row BUD4)" not in status  # from v1.1139 (row ITEMS1)
    assert "; v1.1135, " not in status and "(row TASK3)" not in status  # from v1.1140 (row REPBY1)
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
