"""DESIGN 12.14 v1.1141 (row CI38f, fix CI: `evidence` run 52064140188): the tau2-bench converter's
`REFUSED_ATTEMPTS` rises from 6 to 12, so a file refused with HTTP 429 or 503 gets twelve attempts and the waits of
v1.1130 (the larger of `_wait_s(exc)` and `min(WAIT_DEFAULT * 2 ** (k - 1), WAIT_CAP)` after its k-th refusal on an
attempt but the last), 10, 20, 40 and then 60 seconds, 550 per file where it was 190 (660 at most when
`Retry-After` asks more, as 12.14 says from v1.1142, review iter-1136 must-fix 1). In run 52064140188
the converter stopped on `o4-mini-2025-04-16_retail_default_gpt-4.1-2025-04-14_4trials.json: download failed: HTTP
Error 503: Backend.max_conn reached` 340.56 s after it started, six refused attempts with v1.1130's five waits.
`ATTEMPTS = 3` for a file never refused, `WAIT_DEFAULT`, `WAIT_CAP`, `TIMEOUT` and the LiveCodeBench converter are
unchanged. Committed ahead of the code (v1.1141 red commit). From v1.1142 (row CI38g) the LiveCodeBench converter takes
the same rule (tests/test_livecodebench_refused_attempts_v1_1142.py), so the test here that held it unchanged holds
it free of v1.1141 alone.
"""

import email.message
import hashlib
import importlib.util
import io
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
SCRIPT = ROOT / "evidence" / "tau2-bench" / "convert.py"
LCB = ROOT / "evidence" / "livecodebench" / "convert.py"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
BODY = b'{"a": 1}\n'
NAME = "o4-mini-2025-04-16_retail_default_gpt-4.1-2025-04-14_4trials.json"  # the file run 52064140188 stopped on
WAITS = [10, 20, 40, 60, 60, 60, 60, 60, 60, 60, 60]  # after refusals 1 to 11; the twelfth attempt is the last


def load(path=SCRIPT, name="tau2_refused_attempts_v1_1141"):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def http_error(code, retry_after=None):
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
    url = mod.BASE_URL + NAME
    pending, calls = list(failures), []

    def urlopen(target, timeout=None):
        assert target == url and timeout == 60
        calls.append("open")
        if pending:
            raise pending.pop(0)
        return io.BytesIO(BODY)

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(time, "sleep", lambda seconds: calls.append(("sleep", seconds)))
    return mod, calls, tmp_path / "cache" / NAME


def expected(waits):
    calls = ["open"]
    for seconds in waits:
        calls += [("sleep", seconds), "open"]
    return calls


def test_the_constant_and_its_comment():
    mod = load()
    assert mod.REFUSED_ATTEMPTS == 12
    assert (mod.ATTEMPTS, mod.WAIT_DEFAULT, mod.WAIT_CAP, mod.TIMEOUT) == (3, 10, 60, 60)
    [line] = [x for x in SCRIPT.read_text(encoding="utf-8").split("\n") if x.startswith("REFUSED_ATTEMPTS = ")]
    assert line.startswith("REFUSED_ATTEMPTS = 12  # ") and "12.14 v1.1130" in line and "v1.1141" in line
    assert "row CI38f" in line and "6 until v1.1141" in line


@pytest.mark.parametrize("code, reason", [(429, "Too Many Requests"), (503, "Backend.max_conn reached")])
def test_twelve_refusals_wait_eleven_times_then_name_the_file(monkeypatch, tmp_path, code, reason):
    mod, calls, dest = run(monkeypatch, tmp_path, [http_error(code)] * 12)
    with pytest.raises(OSError) as info:
        mod.fetch(tmp_path / "cache")
    assert calls == expected(WAITS) and calls.count("open") == 12
    assert sum(seconds for kind, seconds in calls[1::2]) == 550
    assert str(info.value) == f"{NAME}: download failed: HTTP Error {code}: {reason}"
    assert isinstance(info.value.__cause__, urllib.error.HTTPError)
    assert not dest.exists() and not list((tmp_path / "cache").rglob("*.part"))


def test_twelve_refusals_asking_the_cap_wait_660_seconds(monkeypatch, tmp_path):
    # added at v1.1142 (row CI38g, review iter-1136 must-fix 1): with Retry-After at the cap every wait is 60
    mod, calls, dest = run(monkeypatch, tmp_path, [http_error(503, "60")] * 12)
    with pytest.raises(OSError):
        mod.fetch(tmp_path / "cache")
    assert calls == expected([60] * 11) and sum(seconds for kind, seconds in calls[1::2]) == 660
    assert not dest.exists() and not list((tmp_path / "cache").rglob("*.part"))


@pytest.mark.parametrize("refusals", [6, 11])
def test_six_or_eleven_refusals_then_a_success_keep_the_file(monkeypatch, tmp_path, refusals):
    # six refusals ended the fetch to v1.1140 (run 52064140188); eleven are the most a kept file can meet
    mod, calls, dest = run(monkeypatch, tmp_path, [http_error(503)] * refusals)
    assert mod.fetch(tmp_path / "cache") == tmp_path / "cache"
    assert calls == expected(WAITS[:refusals])
    assert dest.read_bytes() == BODY and not list((tmp_path / "cache").rglob("*.part"))


def test_a_refusal_then_timeouts_end_at_the_twelfth_attempt(monkeypatch, tmp_path):
    mod, calls, dest = run(monkeypatch, tmp_path, [http_error(503)] + [TimeoutError("The read operation timed out")] * 11)
    with pytest.raises(OSError) as info:
        mod.fetch(tmp_path / "cache")
    assert calls == ["open", ("sleep", 10)] + ["open"] * 11
    assert str(info.value) == f"{NAME}: download failed: The read operation timed out"


@pytest.mark.parametrize("failure", [TimeoutError("t"), http_error(404), http_error(500)], ids=["timeout", "404", "500"])
def test_a_file_never_refused_still_ends_after_three_attempts_at_once(monkeypatch, tmp_path, failure):
    mod, calls, dest = run(monkeypatch, tmp_path, [failure] * 3)
    with pytest.raises(OSError):
        mod.fetch(tmp_path / "cache")
    assert calls == ["open", "open", "open"]


def test_the_livecodebench_converter_is_unchanged_by_v1_1141():
    # named test_the_livecodebench_converter_is_unchanged until v1.1142 (row CI38g), which gives it REFUSED_ATTEMPTS
    text = LCB.read_text(encoding="utf-8")
    assert "ATTEMPTS = 3" in text and "v1.1141" not in text and "CI38f" not in text


def test_fetch_says_so():
    doc = " ".join(load().fetch.__doc__.split())
    for words in ("v1.1141", "row CI38f", "REFUSED_ATTEMPTS", "12", "550"):
        assert words in doc, words


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _section(number):
    lines = _lines()
    start = next(i for i, line in enumerate(lines) if line.startswith(f"### {number} "))
    end = next(i for i in range(start + 1, len(lines)) if lines[i].startswith("### "))
    return lines[start:end]


def _no_dash(text):
    return not any(d in text for d in NO_DASH)


# restated at v1.1142 (row CI38g, review iter-1136 must-fix 1): 660 s at most when Retry-After asks more
RULE = ("From v1.1130 (row CI38e) a file's first 429 or 503 raises its attempts from 3 to `REFUSED_ATTEMPTS`, 12 from "
        "v1.1141 (row CI38f) and 6 before, and the wait after its k-th refusal on an attempt but the last is the larger "
        "of `_wait_s(exc)` and `min(WAIT_DEFAULT * 2 ** (k - 1), WAIT_CAP)`: 10, 20, 40 and then 60 seconds, 550 of "
        "waiting per file (190 before), or 660 at most (v1.1142) when `Retry-After` asks more, since two waits of 10 "
        "did not outlast the refusal in `evidence` run "
        "51948757605, nor five, 190 s, in run 52064140188, whose converter stopped after 340.56 s; every other error is "
        "still retried at once and the last attempt never waits.")


def test_12_14_states_the_rule_within_its_held_size():
    body = _section("12.14")
    [fetch] = [line for line in body if line.startswith("- `default_cache_dir()` is ")]
    assert fetch.endswith(" (v1.51). " + RULE + " `verify(path, size, sha256)` as in 12.6")
    assert fetch.count("v1.1141") == 1 and fetch.count("REFUSED_ATTEMPTS = 6") == 0 and _no_dash(fetch)
    assert len(("\n".join(body) + "\n").encode("utf-8")) <= 22_463  # tests/test_design_budget.py PENDING["12.14"]
    for number in ("12.13", "12.16"):
        assert "v1.1141" not in "\n".join(_section(number)), number


LINE = ("- v1.1141 (2026-12-26): spec, code and tests (12.14, row CI38f, fix CI: `evidence` run 52064140188). The "
        "tau2-bench converter's `REFUSED_ATTEMPTS` rises from 6 to 12, so a file refused with HTTP 429 or 503 waits "
        "10, 20, 40 and then 60 seconds between attempts, 550 at most where it was 190; every other rule of v1.1130 "
        "holds. Why: in that run six refused attempts at one file ended the job 340.56 s into the converter.")
CLAUSE = ("v1.1141, spec, code and tests: the tau2-bench converter gives a file refused with HTTP 429 or 503 "
          "`REFUSED_ATTEMPTS = 12` attempts, 550 s of waiting at most, where 6 attempts and 190 s did not outlast the "
          "refusal in `evidence` run 52064140188 (row CI38f)")


def test_the_changelog_holds_v1_1141_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1141_and_the_status_line_leads_with_it until v1.1142 (row CI38g),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1141_and_its_clause_comes_second_in_the_status_line until v1.1145 (row EST1a),
    # whose clause made v1.1141's the line's last, and
    # test_the_changelog_holds_v1_1141_and_its_clause_ends_the_status_line until v1.1146 (row SPLIT1),
    # whose clause pushed v1.1141's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-64] == LINE
    assert line[-65].startswith("- v1.1140 (2026-12-26): ")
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
    assert sum(x.startswith("- v1.1141 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row CI38g); v1.1141, " not in status and CLAUSE not in status  # from v1.1146 (row SPLIT1), whose clause pushed v1.1141's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row TASK4)" not in status and "; v1.1136, " not in status  # from v1.1204 (row CL1)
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
