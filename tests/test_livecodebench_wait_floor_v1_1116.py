"""DESIGN 12.16 v1.1116 (row CI38c, fix CI: `evidence` run 51823148947): after an attempt but the last raises
`urllib.error.HTTPError` with code 429 or 503, the LiveCodeBench converter's `fetch` waits at least `WAIT_DEFAULT`
(10 seconds) before the next, so a `Retry-After` of 0 to 9 waits 10 where v1.1107 waited it as given; 10 to 60 is
waited as given, more is the cap, 60, and a missing or non-digit header waits 10, as from v1.1107. Every other error is
still retried at once and the last attempt never waits. In run 51823148947 the converter's whole run, the four files
before the fifth included, took 4.34 s and ended on the fifth file's last attempt, so any waits between its attempts
were short; the log shows no header, so a short `Retry-After` is one reading of it and errors of another kind another
(row CI38b).
Committed ahead of the code (v1.1116 red commit).
From v1.1142 (row CI38g, tests/test_livecodebench_refused_attempts_v1_1142.py) a refused file gets
`REFUSED_ATTEMPTS = 12` attempts and waits of at least 10, 20, 40 and then 60 seconds, so the tests here that count a
refused file's attempts or its waits after a second refusal, and the Waits bullet, which v1.1142 extends, are
restated for it.
"""

import email.message
import hashlib
import importlib.util
import io
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
SCRIPT = ROOT / "evidence" / "livecodebench" / "convert.py"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
BODY = b'{"a": 1}\n'
NAME = "Claude-Opus-4 (Thinking)/x.json"
OTHERS = ("evidence/routerbench/convert.py", "evidence/autobench-2026/convert.py",  # tau2-bench waits from v1.1129 (row CI38d)
          "evidence/llmrouterbench/convert.py", "evidence/response-bank/convert.py",
          "evidence/registry-pair/convert.py", "evidence/longtail-swe/convert.py",  # ledger waits from v1.1147 (row CI38h)
          "research/escalation_signals.py", "research/escalation_public_tests.py")


def load():
    spec = importlib.util.spec_from_file_location("lcb_wait_floor_v1_1116", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def http_error(code, retry_after=None, headers=True):
    hdrs = None
    if headers:
        hdrs = email.message.Message()
        if retry_after is not None:
            hdrs["Retry-After"] = retry_after
    reason = {429: "Too Many Requests", 503: "Backend.max_conn reached"}.get(code, "Error")
    error = urllib.error.HTTPError("https://example.invalid/x", code, reason, hdrs, None)
    error.close()  # fetch reads no error body; closed, the fake warns of nothing when collected (row RW1)
    return error


def run(monkeypatch, tmp_path, failures):
    """fetch one pinned file whose first attempts raise `failures` in turn; returns the module, the calls (each
    "open" or ("sleep", seconds)) and the cached path."""
    mod = load()
    monkeypatch.setattr(mod, "FILES", {NAME: (len(BODY), hashlib.sha256(BODY).hexdigest())})
    url = mod.BASE_URL + urllib.parse.quote(NAME)
    pending, calls = list(failures), []

    def urlopen(target, timeout=None):
        assert target == url and timeout == 60
        calls.append("open")
        if pending:
            raise pending.pop(0)
        return io.BytesIO(BODY)

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(time, "sleep", lambda seconds: calls.append(("sleep", seconds)))
    return mod, calls, tmp_path / "cache" / "Claude-Opus-4 (Thinking)" / "x.json"


def fetched(monkeypatch, tmp_path, failures):
    mod, calls, dest = run(monkeypatch, tmp_path, failures)
    mod.fetch(tmp_path / "cache")
    assert dest.read_bytes() == BODY and not list((tmp_path / "cache").rglob("*.part"))
    return calls


@pytest.mark.parametrize("code", [429, 503])
@pytest.mark.parametrize("header", ["0", "1", "5", "9", " 0 ", "00", "0009", "\t3", "\u00a04"],
                         ids=["zero", "one", "five", "nine", "padded-zero", "two-zeros", "zeros-nine", "tab", "nbsp"])
def test_a_retry_after_under_the_floor_waits_the_floor(monkeypatch, tmp_path, code, header):
    assert fetched(monkeypatch, tmp_path, [http_error(code, header)]) == ["open", ("sleep", 10), "open"]


@pytest.mark.parametrize("code", [429, 503])
@pytest.mark.parametrize("header, seconds", [("10", 10), ("010", 10), ("11", 11), ("30", 30), ("59", 59), ("60", 60),
                                             ("61", 60), ("3600", 60), ("9" * 5000, 60)],
                         ids=["ten", "zero-ten", "eleven", "thirty", "59", "cap", "cap-plus-1", "hour", "5000-digits"])
def test_a_retry_after_of_ten_or_more_waits_as_from_v1_1107(monkeypatch, tmp_path, code, header, seconds):
    assert fetched(monkeypatch, tmp_path, [http_error(code, header)]) == ["open", ("sleep", seconds), "open"]


@pytest.mark.parametrize("header", [None, "", "soon", "-5", "1.5", "\u0663"],
                         ids=["missing", "empty", "word", "negative", "fraction", "arabic-digit"])
def test_a_missing_or_non_digit_header_still_waits_the_default(monkeypatch, tmp_path, header):
    assert fetched(monkeypatch, tmp_path, [http_error(503, header)]) == ["open", ("sleep", 10), "open"]
    assert fetched(monkeypatch, tmp_path / "none", [http_error(429, headers=False)]) == ["open", ("sleep", 10), "open"]


@pytest.mark.parametrize("failure", [http_error(404, "0"), http_error(500, "0"), http_error(502), http_error(504, "3"),
                                     TimeoutError("The read operation timed out"), ConnectionResetError("reset")],
                         ids=["404", "500", "502", "504", "timeout", "reset"])
def test_every_other_error_is_still_retried_at_once(monkeypatch, tmp_path, failure):
    assert fetched(monkeypatch, tmp_path, [failure]) == ["open", "open"]


def test_twelve_refusals_with_retry_after_0_wait_the_floor_first_then_name_the_file(monkeypatch, tmp_path):
    # named test_three_refusals_with_retry_after_0_wait_the_floor_twice_then_name_the_file until v1.1142 (row CI38g),
    # whose REFUSED_ATTEMPTS = 12 gives a refused file twelve attempts and its doubling steps the waits after the first
    # one reading of run 51823148947, whose log shows no header (review iter-1103 nit 2): before v1.1116 a
    # Retry-After of 0 gave three attempts with no wait between them
    mod, calls, dest = run(monkeypatch, tmp_path, [http_error(503, "0")] * 12)
    with pytest.raises(OSError) as info:
        mod.fetch(tmp_path / "cache")
    assert str(info.value) == f"{NAME}: download failed: HTTP Error 503: Backend.max_conn reached"
    assert isinstance(info.value.__cause__, urllib.error.HTTPError)
    waits = [("sleep", 10), ("sleep", 20), ("sleep", 40)] + [("sleep", 60)] * 8
    assert calls == [x for wait in waits for x in ("open", wait)] + ["open"]
    assert not dest.exists() and not list((tmp_path / "cache").rglob("*.part"))


def test_two_refusals_with_retry_after_0_then_a_success_keep_the_file(monkeypatch, tmp_path):
    calls = fetched(monkeypatch, tmp_path, [http_error(503, "0"), http_error(429, "0")])
    # the second wait 20, not 10, from v1.1142 (row CI38g): the second refusal's step
    assert calls == ["open", ("sleep", 10), "open", ("sleep", 20), "open"]


def test_wait_s_is_never_under_the_default_nor_over_the_cap():
    mod = load()
    assert (mod.ATTEMPTS, mod.WAIT_DEFAULT, mod.WAIT_CAP) == (3, 10, 60)
    for n in range(0, 200):
        for code in (429, 503):
            got = mod._wait_s(http_error(code, str(n)))
            assert type(got) is int and got == min(max(n, mod.WAIT_DEFAULT), mod.WAIT_CAP), (code, n, got)
    assert mod._wait_s(http_error(503, "0")) == mod.WAIT_DEFAULT
    assert mod._wait_s(http_error(404, "0")) is None and mod._wait_s(TimeoutError("t")) is None


def test_the_helper_and_the_constant_say_so():
    mod = load()
    doc = " ".join(mod._wait_s.__doc__.split())
    for words in ("12.16 v1.1107", "v1.1116", "row CI38c", "at least WAIT_DEFAULT", "WAIT_CAP", "None"):
        assert words in doc, words
    text = SCRIPT.read_text(encoding="utf-8")
    line = next(x for x in text.split("\n") if x.startswith("WAIT_DEFAULT = 10  # "))
    assert "the least wait after one" in line and "v1.1116" in line


def test_the_other_eight_functions_are_unchanged_by_v1_1116():
    # named test_the_other_ten_functions_are_unchanged_by_v1_1116 until v1.1129 (row CI38d), which gives the
    # tau2-bench converter the wait (tests/test_tau2_fetch_wait_v1_1129.py), and
    # test_the_other_nine_functions_are_unchanged_by_v1_1116 until v1.1147 (row CI38h), which gives the ledger
    # hand-off script the wait (tests/test_ledger_refused_attempts_v1_1147.py)
    for path in OTHERS:
        text = (ROOT / path).read_text(encoding="utf-8")
        assert "ATTEMPTS = 3" in text and "_wait_s" not in text and "WAIT_DEFAULT" not in text, path


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _section(number):
    lines = _lines()
    start = next(i for i, line in enumerate(lines) if line.startswith(f"### {number} "))
    end = next(i for i in range(start + 1, len(lines)) if lines[i].startswith("### "))
    return lines[start:end]


def _no_dash(text):
    return not any(d in text for d in NO_DASH)


OLD_BULLET = ("- Waits (v1.1107, row CI38a): after an attempt but the last raises `urllib.error.HTTPError` with code 429 "
              "or 503, `fetch` calls `time.sleep(_wait_s(exc))`: the `Retry-After` seconds if the header is the digits "
              "0 to 9 alone once stripped, at most `WAIT_CAP = 60`, else `WAIT_DEFAULT = 10`; any other error is retried "
              "at once, as 12.13's other ten functions do until row CI38b. Why: in `evidence` run 51741002015 the last "
              "of three at-once attempts got `HTTP Error 503: Backend.max_conn reached`.")
# `other ten functions` until v1.1129 (row CI38d), whose tau2-bench wait makes them nine, and `other nine` until
# v1.1147 (row CI38h), whose ledger wait makes them eight
BULLET = ("- Waits (v1.1107, row CI38a; floor v1.1116, row CI38c): after an attempt but the last raises "
          "`urllib.error.HTTPError` with code 429 or 503, `fetch` calls `time.sleep(_wait_s(exc))`: the `Retry-After` "
          "seconds if the header is the digits 0 to 9 alone once stripped, at least `WAIT_DEFAULT = 10` (v1.1116) and at "
          "most `WAIT_CAP = 60`, else `WAIT_DEFAULT`; any other error is retried at once, as 12.13's other eight functions "
          "do until row CI38b. Why: in `evidence` runs 51741002015 and 51823148947 the last of three attempts got "
          "`HTTP Error 503: Backend.max_conn reached`.")


def test_12_16_restates_its_waits_bullet_in_place_with_the_floor():
    body = _section("12.16")
    assert body[0].endswith("; difficulty v1.526; waits v1.1107)")
    at = next(i for i, line in enumerate(body) if line.startswith("- `default_cache_dir()` is "))
    # the bullet starts with BULLET from v1.1142 (row CI38g), whose sentence follows it
    assert body[at + 1].startswith(BULLET + " From v1.1142 (row CI38g) ") and sum(line.startswith("- Waits (") for line in body) == 1
    assert OLD_BULLET not in "\n".join(_lines())
    assert _no_dash(BULLET) and len(("\n".join(body) + "\n").encode("utf-8")) <= 15_000
    mod = load()
    assert f"`WAIT_CAP = {mod.WAIT_CAP}`" in BULLET and f"`WAIT_DEFAULT = {mod.WAIT_DEFAULT}`" in BULLET


def test_12_13_is_unchanged_by_v1_1116():
    body = "\n".join(_section("12.13"))
    assert "v1.1116" not in body and "WAIT_DEFAULT" not in body and "CI38c" not in body


LINE = ("- v1.1116 (2026-12-25): spec, code and tests (12.16, row CI38c, fix CI: `evidence` run 51823148947). After an "
        "HTTP 429 or 503 on an attempt but the last, the LiveCodeBench converter's `fetch` waits at least `WAIT_DEFAULT`, "
        "10 seconds, so a `Retry-After` of 0 to 9 waits 10 where v1.1107 waited it as given, 10 to 60 as given and more "
        "the cap, 60; every other error is still retried at once (row CI38b). Why: in that run the converter stopped on "
        "`HTTP Error 503: Backend.max_conn reached` 4.34 s after it started.")
CLAUSE = ("v1.1116, spec, code and tests: the LiveCodeBench converter's `fetch` waits at least 10 seconds after an HTTP "
          "429 or 503, where v1.1107 waited a shorter `Retry-After` as given, so a `Retry-After: 0` no longer gives the "
          "next attempt at once (row CI38c)")


def test_the_changelog_holds_v1_1116_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1116_and_the_status_line_leads_with_it until v1.1117 (row SLICE3),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1116_and_its_clause_comes_second_in_the_status_line until v1.1120 (row HEALTH4),
    # whose clause made v1.1116's the line's last, and
    # test_the_changelog_holds_v1_1116_and_its_clause_ends_the_status_line until v1.1121 (row FAM1b),
    # whose clause pushed v1.1116's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-89] == LINE
    assert line[-90].startswith("- v1.1115 (2026-12-25): ")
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
    assert sum(x.startswith("- v1.1116 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row SLICE3); v1.1116, " not in status and CLAUSE not in status  # from v1.1121 (row FAM1b), whose clause pushed v1.1116's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row TASKN3)" not in status and "; v1.1111, " not in status  # from v1.1204 (row CL1)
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
