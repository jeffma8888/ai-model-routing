"""DESIGN 12.14 v1.1130 (row CI38e, fix CI: `evidence` run 51948757605): a file's first HTTP 429 or 503 raises the
tau2-bench converter's attempts at it from `ATTEMPTS = 3` to `REFUSED_ATTEMPTS`, 6 at v1.1130 (12 from v1.1141), and the
wait after its k-th refusal on an attempt but the last is the larger of `_wait_s(exc)` (the v1.1129 rule, 12.16's) and
`min(WAIT_DEFAULT * 2 ** (k - 1), WAIT_CAP)`: 10, 20, 40, 60 and 60 seconds, 190 per file at v1.1130 (550 from
v1.1141; 300 and 660 at most when `Retry-After` asks more, v1.1142). Every other error is
still retried at once, a file never refused keeps its three attempts, and the last attempt never waits. In run
51948757605 the converter stopped on `claude-3-7-sonnet-20250219_retail_default_gpt-4.1-2025-04-14_4trials.json:
download failed: HTTP Error 503: Backend.max_conn reached` 31.03 s after it started, three refused attempts with two
10-second waits between. The LiveCodeBench converter and the nine functions of row CI38b are unchanged.
Committed ahead of the code (v1.1130 red commit). From v1.1141 (row CI38f, tests/test_tau2_refused_attempts_v1_1141.py)
`REFUSED_ATTEMPTS` is 12, so the tests here that count a refused file's attempts and 12.14's rule are restated for it.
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
NAME = "claude-3-7-sonnet-20250219_retail_default_gpt-4.1-2025-04-14_4trials.json"  # the file run 51948757605 stopped on
# the ledger hand-off script waits from v1.1147 (row CI38h, tests/test_ledger_refused_attempts_v1_1147.py)
EIGHT = ("evidence/routerbench/convert.py", "evidence/autobench-2026/convert.py", "evidence/llmrouterbench/convert.py",
        "evidence/response-bank/convert.py", "evidence/registry-pair/convert.py",
        "evidence/longtail-swe/convert.py", "research/escalation_signals.py", "research/escalation_public_tests.py")
STEPS = [("sleep", 10), ("sleep", 20), ("sleep", 40), ("sleep", 60), ("sleep", 60)]


def load(path=SCRIPT, name="tau2_refusal_backoff_v1_1130"):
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


def fetched(monkeypatch, tmp_path, failures):
    mod, calls, dest = run(monkeypatch, tmp_path, failures)
    assert mod.fetch(tmp_path / "cache") == tmp_path / "cache"
    assert dest.read_bytes() == BODY and not list((tmp_path / "cache").rglob("*.part"))
    return calls


def failed(monkeypatch, tmp_path, failures):
    mod, calls, dest = run(monkeypatch, tmp_path, failures)
    with pytest.raises(OSError) as info:
        mod.fetch(tmp_path / "cache")
    assert not dest.exists() and not list((tmp_path / "cache").rglob("*.part"))
    return calls, info.value


def test_the_constants():
    mod = load()
    # REFUSED_ATTEMPTS 6 until v1.1141 (row CI38f)
    assert (mod.ATTEMPTS, mod.REFUSED_ATTEMPTS, mod.WAIT_DEFAULT, mod.WAIT_CAP, mod.TIMEOUT) == (3, 12, 10, 60, 60)
    line = next(x for x in SCRIPT.read_text(encoding="utf-8").split("\n") if x.startswith("REFUSED_ATTEMPTS = 12  # "))
    assert "12.14 v1.1130" in line


@pytest.mark.parametrize("code, reason", [(429, "Too Many Requests"), (503, "Backend.max_conn reached")])
def test_six_refusals_wait_six_times_then_keep_the_file(monkeypatch, tmp_path, code, reason):
    # named test_six_refusals_wait_five_times_then_name_the_file until v1.1141 (row CI38f), whose
    # REFUSED_ATTEMPTS = 12 gives the sixth refusal a wait and a seventh attempt; the twelve-refusal end and its
    # words are tests/test_tau2_refused_attempts_v1_1141.py's
    calls = fetched(monkeypatch, tmp_path, [http_error(code)] * 6)
    assert calls == ["open", STEPS[0], "open", STEPS[1], "open", STEPS[2], "open", STEPS[3], "open", STEPS[4], "open",
                     ("sleep", 60), "open"]
    assert sum(seconds for kind, seconds in calls[1::2]) == 250


def test_five_refusals_then_a_success_keep_the_file(monkeypatch, tmp_path):
    calls = fetched(monkeypatch, tmp_path, [http_error(503)] * 5)
    assert calls == ["open", STEPS[0], "open", STEPS[1], "open", STEPS[2], "open", STEPS[3], "open", STEPS[4], "open"]


def test_a_retry_after_over_the_step_waits_as_given_up_to_the_cap(monkeypatch, tmp_path):
    calls = fetched(monkeypatch, tmp_path, [http_error(503, "45")] * 3)
    assert calls == ["open", ("sleep", 45), "open", ("sleep", 45), "open", ("sleep", 45), "open"]
    calls = fetched(monkeypatch, tmp_path / "hour", [http_error(429, "3600")] * 2)
    assert calls == ["open", ("sleep", 60), "open", ("sleep", 60), "open"]


def test_a_retry_after_under_the_step_waits_the_step(monkeypatch, tmp_path):
    calls = fetched(monkeypatch, tmp_path, [http_error(503, "15")] * 4)
    assert calls == ["open", ("sleep", 15), "open", ("sleep", 20), "open", ("sleep", 40), "open", ("sleep", 60), "open"]


@pytest.mark.parametrize("failure", [TimeoutError("t"), ConnectionResetError("reset"), http_error(404), http_error(500)],
                         ids=["timeout", "reset", "404", "500"])
def test_a_file_never_refused_keeps_three_attempts_at_once(monkeypatch, tmp_path, failure):
    calls, error = failed(monkeypatch, tmp_path, [failure] * 3)
    assert calls == ["open", "open", "open"] and str(error).startswith(f"{NAME}: download failed: ")


def test_a_refusal_after_two_timeouts_raises_the_limit(monkeypatch, tmp_path):
    calls = fetched(monkeypatch, tmp_path, [TimeoutError("t"), TimeoutError("t"), http_error(503)])
    assert calls == ["open", "open", "open", STEPS[0], "open"]


def test_the_step_counts_refusals_not_attempts(monkeypatch, tmp_path):
    calls = fetched(monkeypatch, tmp_path, [http_error(503), TimeoutError("t"), http_error(429)])
    assert calls == ["open", STEPS[0], "open", "open", STEPS[1], "open"]


def test_a_refusal_then_timeouts_end_at_the_twelfth_attempt(monkeypatch, tmp_path):
    # named test_a_refusal_then_timeouts_end_at_the_sixth_attempt until v1.1141 (row CI38f)
    calls, error = failed(monkeypatch, tmp_path, [http_error(503)] + [TimeoutError("The read operation timed out")] * 11)
    assert calls == ["open", STEPS[0]] + ["open"] * 11
    assert str(error) == f"{NAME}: download failed: The read operation timed out"


def test_each_file_starts_with_three_attempts_and_the_first_step(monkeypatch, tmp_path):
    # review iter-1118 should-fix 1: the limit, the refusal count and the attempt count start afresh for each file,
    # so a file after a refused one waits 10 at its first refusal and a never-refused one ends after three attempts
    mod = load()
    names = ["a.json", "b.json", "c.json"]
    monkeypatch.setattr(mod, "FILES", {n: (len(BODY), hashlib.sha256(BODY).hexdigest()) for n in names})
    plan = {"a.json": [http_error(503) for _ in range(3)], "b.json": [http_error(429)],
            "c.json": [TimeoutError("t") for _ in range(3)]}
    calls = []

    def urlopen(target, timeout=None):
        assert target.startswith(mod.BASE_URL) and timeout == 60
        name = target[len(mod.BASE_URL):]
        calls.append(name)
        if plan[name]:
            raise plan[name].pop(0)
        return io.BytesIO(BODY)

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(time, "sleep", lambda seconds: calls.append(("sleep", seconds)))
    with pytest.raises(OSError) as info:
        mod.fetch(tmp_path / "cache")
    assert str(info.value) == "c.json: download failed: t"
    assert calls == ["a.json", STEPS[0], "a.json", STEPS[1], "a.json", STEPS[2], "a.json",
                     "b.json", STEPS[0], "b.json", "c.json", "c.json", "c.json"]
    assert [p.name for p in sorted((tmp_path / "cache").iterdir())] == ["a.json", "b.json"]


def test_a_verify_failure_is_still_not_retried(monkeypatch, tmp_path):
    mod, calls, dest = run(monkeypatch, tmp_path, [http_error(503)])
    monkeypatch.setattr(mod, "FILES", {NAME: (len(BODY), "0" * 64)})
    with pytest.raises(ValueError, match="expected sha256"):
        mod.fetch(tmp_path / "cache")
    assert calls == ["open", STEPS[0], "open"] and not dest.exists()


def test_wait_s_and_the_eight_functions_are_unchanged():
    # named test_wait_s_and_the_other_functions_are_unchanged until v1.1142 (row CI38g), which gives the LiveCodeBench
    # converter REFUSED_ATTEMPTS and this rule (tests/test_livecodebench_refused_attempts_v1_1142.py), and
    # test_wait_s_and_the_nine_functions_are_unchanged until v1.1147 (row CI38h), which gives the ledger hand-off
    # script both (tests/test_ledger_refused_attempts_v1_1147.py)
    mod, lcb = load(), load(LCB, "tau2_refusal_backoff_v1_1130_lcb")
    for code in (429, 503, 404):
        for header in (None, "0", "7", "17", "61", "x"):
            exc = http_error(code, header)
            assert mod._wait_s(exc) == lcb._wait_s(exc), (code, header)
    assert (mod.ATTEMPTS, mod.REFUSED_ATTEMPTS) == (lcb.ATTEMPTS, lcb.REFUSED_ATTEMPTS)  # from v1.1142 (row CI38g)
    for path in EIGHT:
        text = (ROOT / path).read_text(encoding="utf-8")
        assert "ATTEMPTS = 3" in text and "REFUSED_ATTEMPTS" not in text and "_wait_s" not in text, path


def test_fetch_says_so():
    doc = " ".join(load().fetch.__doc__.split())
    for words in ("REFUSED_ATTEMPTS", "v1.1130", "row CI38e", "WAIT_DEFAULT * 2 ** (k - 1)", "WAIT_CAP"):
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


# restated at v1.1141 (row CI38f), REFUSED_ATTEMPTS 12 and its waits (tests/test_tau2_refused_attempts_v1_1141.py RULE),
# and at v1.1142 (row CI38g, review iter-1136 must-fix 1): 660 s at most when Retry-After asks more
RULE = ("From v1.1130 (row CI38e) a file's first 429 or 503 raises its attempts from 3 to `REFUSED_ATTEMPTS`, 12 from "
        "v1.1141 (row CI38f) and 6 before, and the wait after its k-th refusal on an attempt but the last is the larger "
        "of `_wait_s(exc)` and `min(WAIT_DEFAULT * 2 ** (k - 1), WAIT_CAP)`: 10, 20, 40 and then 60 seconds, 550 of "
        "waiting per file (190 before), or 660 at most (v1.1142) when `Retry-After` asks more, since two waits of 10 "
        "did not outlast the refusal in `evidence` run "
        "51948757605, nor five, 190 s, in run 52064140188, whose converter stopped after 340.56 s; every other error is "
        "still retried at once and the last attempt never waits.")
TEST_STATUS = ("  - Test status: `tests/test_evidence_tau2_calls.py` was committed before the code, its tests of the new "
               "behaviour under strict `xfail` markers naming what the v1.75 converter raised, which the implementing "
               "commit (v1.77) removed, so they are plain tests")  # review iter-1118 should-fix 2: no test count


def test_12_14_states_the_rule_within_its_held_size():
    body = _section("12.14")
    [fetch] = [line for line in body if line.startswith("- `default_cache_dir()` is ")]
    assert fetch.endswith(" (v1.51). " + RULE + " `verify(path, size, sha256)` as in 12.6")
    assert fetch.count("v1.1130") == 1 and fetch.count("v1.1129") == 1 and _no_dash(fetch)
    assert body.count(TEST_STATUS) == 1 and "a helper that raises `AssertionError` when none comes" not in "\n".join(body)
    assert len(("\n".join(body) + "\n").encode("utf-8")) <= 22_463  # tests/test_design_budget.py PENDING["12.14"]
    for number in ("12.13", "12.16"):
        text = "\n".join(_section(number))
        assert "v1.1130" not in text and "CI38e" not in text, number
    assert "REFUSED_ATTEMPTS" not in "\n".join(_section("12.13"))  # 12.16 states it from v1.1142 (row CI38g)


LINE = ("- v1.1130 (2026-12-26): spec, code and tests (12.14, row CI38e, fix CI: `evidence` run 51948757605). A file's "
        "first HTTP 429 or 503 raises the tau2-bench converter's attempts at it from `ATTEMPTS = 3` to "
        "`REFUSED_ATTEMPTS = 6`, and the wait after its k-th refusal is the larger of `_wait_s(exc)` and 10 times 2 to "
        "the k - 1 seconds, at most 60; every other error is still retried at once. Why: in that run three refused "
        "attempts with two 10-second waits ended the job 31.03 s into the converter.")
CLAUSE = ("v1.1130, spec, code and tests: the tau2-bench converter's `fetch` gives a refused file six attempts where it had "
          "three, its waits doubling from 10 seconds to 60, so a `Backend.max_conn reached` refusal that outlasts two "
          "10-second waits no longer ends the `evidence` job (row CI38e)")


def test_the_changelog_holds_v1_1130_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1130_and_the_status_line_leads_with_it until v1.1131 (row BUD3),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1130_and_its_clause_comes_second_in_the_status_line until v1.1134 (row BUD4),
    # whose clause made v1.1130's the line's last, and
    # test_the_changelog_holds_v1_1130_and_its_clause_ends_the_status_line until v1.1135 (row TASK3),
    # whose clause pushed v1.1130's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-75] == LINE
    assert line[-76].startswith("- v1.1129 (2026-12-26): ")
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
    assert sum(x.startswith("- v1.1130 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row BUD3); v1.1130, " not in status and CLAUSE not in status  # from v1.1135 (row TASK3), whose clause pushed v1.1130's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row PRIOR2)" not in status and "; v1.1125, " not in status  # from v1.1204 (row CL1)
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
