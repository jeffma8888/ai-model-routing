"""DESIGN 12.16 v1.1148 (row CI38i, fix CI: `evidence` run 52139703965): the LiveCodeBench converter's `fetch` takes a
download whose size is not its `FILES` size as a failed attempt, retried at once by the rule any other error gets
(three attempts, or the twelve a refused file has from v1.1142), and the last such attempt is raised as 12.14's
`OSError` naming the file, `got N of M bytes`; to v1.1147 its `verify` raised the size `ValueError` with no second
attempt. A hash mismatch at the right size is still `verify`'s `ValueError` at once. In run 52139703965 the body of
`O3-Mini-2025-01-31 (Low)/Scenario.codegeneration_1_0.2_eval_all.json` ended 32,768 of its 6,836,877 bytes in with no
error (`http.client.HTTPResponse.read(amt)` returns `b""` when the connection closes before its `Content-Length`), and
the job stopped on `error: Scenario.codegeneration_1_0.2_eval_all.json.part: size 32768, expected 6836877`, 67.353 s
into the converter. 12.16 makes room by dropping its fetch bullet's v1.94 history clause and its Test status line's
xfail provenance. The other download functions are unchanged (row CI38j). Committed ahead of the code (v1.1148 red
commit).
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
TAU2 = ROOT / "evidence" / "tau2-bench" / "convert.py"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
BODY = b'{"a": 1}\n'
NAME = "O3-Mini-2025-01-31 (Low)/Scenario.codegeneration_1_0.2_eval_all.json"  # the file run 52139703965 stopped on


def load(path=SCRIPT, name="lcb_short_body_v1_1148"):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def http_error(code):
    reason = {429: "Too Many Requests", 503: "Backend.max_conn reached"}.get(code, "Error")
    error = urllib.error.HTTPError("https://example.invalid/x", code, reason, email.message.Message(), None)
    error.close()  # fetch reads no error body; closed, the fake warns of nothing when collected (row RW1)
    return error


def run(monkeypatch, tmp_path, answers, files=None):
    """fetch with `urlopen` giving `answers` in turn, each a body (bytes) or an exception to raise, then BODY; returns
    the module, the calls (each "open" or ("sleep", seconds)) and the cached path of NAME."""
    mod = load()
    monkeypatch.setattr(mod, "FILES", files or {NAME: (len(BODY), hashlib.sha256(BODY).hexdigest())})
    pending, calls = list(answers), []

    def urlopen(target, timeout=None):
        assert target == mod.BASE_URL + urllib.parse.quote(NAME) and timeout == 60
        calls.append("open")
        answer = pending.pop(0) if pending else BODY
        if isinstance(answer, BaseException):
            raise answer
        return io.BytesIO(answer)

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(time, "sleep", lambda seconds: calls.append(("sleep", seconds)))
    return mod, calls, tmp_path / "cache" / "O3-Mini-2025-01-31 (Low)" / "Scenario.codegeneration_1_0.2_eval_all.json"


def fetched(monkeypatch, tmp_path, answers):
    mod, calls, dest = run(monkeypatch, tmp_path, answers)
    assert mod.fetch(tmp_path / "cache") == tmp_path / "cache"
    assert dest.read_bytes() == BODY and not list((tmp_path / "cache").rglob("*.part"))
    return calls


def failed(monkeypatch, tmp_path, answers, files=None, error=OSError):
    mod, calls, dest = run(monkeypatch, tmp_path, answers, files)
    with pytest.raises(error) as info:
        mod.fetch(tmp_path / "cache")
    assert not dest.exists() and not list((tmp_path / "cache").rglob("*.part"))
    return calls, info.value


@pytest.mark.parametrize("body", [BODY[:4], b"", BODY + b"\n"], ids=["short", "empty", "past-its-size"])
def test_a_body_of_another_size_then_the_file_keeps_it(monkeypatch, tmp_path, body):
    # to v1.1147 the first such body ended the fetch at its verify (run 52139703965)
    assert fetched(monkeypatch, tmp_path, [body]) == ["open", "open"]
    assert fetched(monkeypatch, tmp_path / "two", [body, body]) == ["open", "open", "open"]


def test_three_short_bodies_name_the_file_and_the_sizes(monkeypatch, tmp_path):
    calls, error = failed(monkeypatch, tmp_path, [BODY[:4]] * 3)
    assert calls == ["open", "open", "open"]
    assert str(error) == f"{NAME}: download failed: got 4 of {len(BODY)} bytes"
    assert type(error) is OSError and type(error.__cause__) is OSError and not isinstance(error, ValueError)


def test_the_run_52139703965_case(monkeypatch, tmp_path):
    pinned = {NAME: (6836877, "4f4bed0e765eb9ff8fbc909a78225f9c40c41775aeae670e5ef9ddd42a24d3b5")}
    assert load().FILES[NAME] == pinned[NAME]
    calls, error = failed(monkeypatch, tmp_path, [b"x" * 32768] * 3, pinned)
    assert calls == ["open", "open", "open"]
    assert str(error) == f"{NAME}: download failed: got 32768 of 6836877 bytes"


def test_a_short_body_counts_in_a_refused_files_twelve_attempts(monkeypatch, tmp_path):
    calls, error = failed(monkeypatch, tmp_path, [http_error(503)] + [BODY[:4]] * 11)
    assert calls == ["open", ("sleep", 10)] + ["open"] * 11  # a short body is retried at once, never waited
    assert str(error) == f"{NAME}: download failed: got 4 of {len(BODY)} bytes"
    assert fetched(monkeypatch, tmp_path / "later", [BODY[:4], http_error(503), BODY[:4]]) == [
        "open", "open", ("sleep", 10), "open", "open"]  # the refusal on the second raises the limit to twelve


def test_a_hash_mismatch_at_its_size_is_still_raised_at_once(monkeypatch, tmp_path):
    other = b'{"a": 2}\n'
    assert len(other) == len(BODY) and other != BODY
    calls, error = failed(monkeypatch, tmp_path, [other] * 3, error=ValueError)
    assert calls == ["open"]
    assert str(error) == (f"Scenario.codegeneration_1_0.2_eval_all.json.part: sha256 {hashlib.sha256(other).hexdigest()}, "
                          f"expected {hashlib.sha256(BODY).hexdigest()}")


def test_a_cached_file_of_another_size_is_still_a_value_error_left_in_place(monkeypatch, tmp_path):
    mod, calls, dest = run(monkeypatch, tmp_path, [])
    dest.parent.mkdir(parents=True)
    dest.write_bytes(BODY[:4])
    with pytest.raises(ValueError) as info:
        mod.fetch(tmp_path / "cache")
    assert str(info.value) == f"Scenario.codegeneration_1_0.2_eval_all.json: size 4, expected {len(BODY)}"
    assert calls == [] and dest.read_bytes() == BODY[:4]


def test_the_tau2_bench_fetch_still_raises_a_short_body_at_once(monkeypatch, tmp_path):
    # row CI38j gives the other download functions this rule; until then 12.14's verify ends the fetch
    mod = load(TAU2, "lcb_short_body_v1_1148_tau2")
    monkeypatch.setattr(mod, "FILES", {"x.json": (len(BODY), hashlib.sha256(BODY).hexdigest())})
    calls = []

    def urlopen(target, timeout=None):
        calls.append("open")
        return io.BytesIO(BODY[:4])

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(time, "sleep", lambda seconds: calls.append(("sleep", seconds)))
    with pytest.raises(ValueError):
        mod.fetch(tmp_path / "tau2")
    assert calls == ["open"] and not list((tmp_path / "tau2").iterdir())


def test_the_code_says_where_the_rule_is():
    text = SCRIPT.read_text(encoding="utf-8")
    assert text.count("12.16 v1.1148") == 1 and text.count("row CI38i") >= 1
    assert 'raise OSError(f"got {got} of {size} bytes")' in text


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _section(number):
    lines = _lines()
    start = next(i for i, line in enumerate(lines) if line.startswith(f"### {number} "))
    end = next(i for i in range(start + 1, len(lines)) if lines[i].startswith("### "))
    return lines[start:end]


def _no_dash(text):
    return not any(d in text for d in NO_DASH)


RULE = (" From v1.1148 (row CI38i) a download of another size than its pin is a failed attempt, retried at once, the "
        "last raised as 12.14's `OSError`; a hash mismatch is still `verify`'s `ValueError` at once. Run "
        "52139703965 got 32,768 of 6,836,877 bytes.")


def test_12_16_states_the_rule_at_the_end_of_its_waits_bullet():
    body = _section("12.16")
    [waits] = [line for line in body if line.startswith("- Waits (v1.1107, row CI38a; floor v1.1116, row CI38c): ")]
    assert waits.endswith("run 52058992036 ended on a third attempt." + RULE)
    assert "\n".join(body).count("v1.1148") == 1 and "\n".join(body).count("CI38i") == 1 and _no_dash(RULE)
    for number in ("12.13", "12.14"):
        assert "v1.1148" not in "\n".join(_section(number)) and "CI38i" not in "\n".join(_section(number))


def test_12_16_makes_room_by_dropping_two_history_clauses():
    body = _section("12.16")
    [fetch] = [line for line in body if line.startswith("- `default_cache_dir()` is ")]
    assert "number past the interpreter's int-string digit limit (v1.94) is a `ValueError` naming it" in fetch
    assert "which v1.62 passed on without the file name" not in fetch and "`read_run` already names it" not in fetch
    [status] = [line for line in body if line.startswith("- Test status: ")]
    assert status.startswith("- Test status: `tests/test_evidence_livecodebench.py` had a strict xfail that v1.62 "
                             "removed, so its tests are plain tests. Every test uses small synthetic problem lists")
    assert "ModuleNotFoundError" not in status and "implementing commit" not in status


LINE = ("- v1.1148 (2026-12-27): spec, code and tests (12.16, row CI38i, fix CI: `evidence` run 52139703965). The "
        "LiveCodeBench converter's `fetch` takes a download whose size is not its pin as a failed attempt, retried at "
        "once and the last raised as the `OSError` naming the path, where `verify` raised it at once, a hash mismatch "
        "still so, and 12.16 drops two history clauses for room. Why: in that run a body cut short with no error failed "
        "the size check at once and ended the job 67.353 s into the converter.")
CLAUSE = ("v1.1148, spec, code and tests: the LiveCodeBench converter's `fetch` takes a download whose size is not its "
          "pin as a failed attempt, retried at once, where a body cut short with no error ended `evidence` run "
          "52139703965 at its `verify` (row CI38i)")


def test_the_changelog_holds_v1_1148_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1148_and_the_status_line_leads_with_it until v1.1149 (row SPLIT1a),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1148_and_its_clause_comes_second_in_the_status_line until v1.1152 (row RW2),
    # whose clause made v1.1148's the line's last, and
    # test_the_changelog_holds_v1_1148_and_its_clause_ends_the_status_line until v1.1153 (row RW2a),
    # whose clause pushed v1.1148's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-57] == LINE
    assert line[-58].startswith("- v1.1147 (2026-12-27): ")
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
    assert sum(x.startswith("- v1.1148 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row SPLIT1a); v1.1148, " not in status and CLAUSE not in status  # from v1.1153 (row RW2a), whose clause pushed v1.1148's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row OUTC1)" not in status and "; v1.1143, " not in status  # from v1.1204 (row CL1)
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
