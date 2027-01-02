"""DESIGN 13.15 v1.1147 (row CI38h, fix CI: `evidence` run 52125875535): the ledger hand-off script's `fetch` takes
the refusal rule of 12.14 (v1.1130, v1.1141) and 12.16 (v1.1142). After an attempt but the last raises an HTTP 429 or
503 it sleeps the larger of `_wait_s(exc)` (12.16's `Retry-After` rule with v1.1116's floor) and
`min(WAIT_DEFAULT * 2 ** (k - 1), WAIT_CAP)` after the file's k-th refusal, and the file's first refusal raises its
attempts from `ATTEMPTS = 3` to `REFUSED_ATTEMPTS = 12`: 10, 20, 40 and then 60 seconds, 550 per file, or 660 at most
when `Retry-After` asks more. Every other error, a `ValueError` included, is still retried at once and raised as the
`OSError` naming the path, a file never refused keeps its three attempts, and the last attempt never waits. In run
52125875535 the script stopped 1.904 s after it started on
`data/ledger/single.jsonl: download failed: HTTP Error 503: Backend.max_conn reached`, three attempts at once. 12.16's
Waits bullet now counts eight other functions of 12.13 that retry at once. Committed ahead of the code (v1.1147 red
commit).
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
SCRIPT = ROOT / "evidence" / "ledger-handoff" / "results.py"
TAU2 = ROOT / "evidence" / "tau2-bench" / "convert.py"
LCB = ROOT / "evidence" / "livecodebench" / "convert.py"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
BODY = b'{"a": 1}\n'
NAME = "data/ledger/single.jsonl"  # the file run 52125875535 stopped on
STEPS = [10, 20, 40, 60, 60, 60, 60, 60, 60, 60, 60]  # after refusals 1 to 11; the twelfth attempt is the last
EIGHT = ("evidence/routerbench/convert.py", "evidence/autobench-2026/convert.py", "evidence/llmrouterbench/convert.py",
         "evidence/response-bank/convert.py", "evidence/registry-pair/convert.py", "evidence/longtail-swe/convert.py",
         "research/escalation_signals.py", "research/escalation_public_tests.py")


def load(path=SCRIPT, name="ledger_refused_attempts_v1_1147"):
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
    return mod, calls, tmp_path / "cache" / "single.jsonl"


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


def expected(waits):
    calls = ["open"]
    for seconds in waits:
        calls += [("sleep", seconds), "open"]
    return calls


def test_the_constants_and_the_comments():
    mod, tau2, lcb = load(), load(TAU2, "ledger_v1_1147_tau2"), load(LCB, "ledger_v1_1147_lcb")
    assert mod.REFUSED_ATTEMPTS == 12 and type(mod.REFUSED_ATTEMPTS) is int
    assert (mod.ATTEMPTS, mod.WAIT_DEFAULT, mod.WAIT_CAP, mod.TIMEOUT) == (3, 10, 60, 60)
    for other in (tau2, lcb):
        assert (mod.ATTEMPTS, mod.REFUSED_ATTEMPTS, mod.WAIT_DEFAULT, mod.WAIT_CAP) == (
            other.ATTEMPTS, other.REFUSED_ATTEMPTS, other.WAIT_DEFAULT, other.WAIT_CAP)
    lines = SCRIPT.read_text(encoding="utf-8").split("\n")
    [line] = [x for x in lines if x.startswith("REFUSED_ATTEMPTS = ")]
    assert line.startswith("REFUSED_ATTEMPTS = 12  # ") and "13.15 v1.1147" in line and "row CI38h" in line
    [attempts] = [x for x in lines if x.startswith("ATTEMPTS = 3  # ")]
    assert "12.13 v1.406" in attempts and "REFUSED_ATTEMPTS once refused (13.15 v1.1147)" in attempts
    for start in ("WAIT_DEFAULT = 10  # ", "WAIT_CAP = 60  # "):
        [x] = [x for x in lines if x.startswith(start)]
        assert "13.15 v1.1147" in x, start


@pytest.mark.parametrize("code, reason", [(429, "Too Many Requests"), (503, "Backend.max_conn reached")])
def test_twelve_refusals_wait_eleven_times_then_name_the_path(monkeypatch, tmp_path, code, reason):
    calls, error = failed(monkeypatch, tmp_path, [http_error(code) for _ in range(12)])
    assert calls == expected(STEPS) and calls.count("open") == 12
    assert sum(seconds for kind, seconds in calls[1::2]) == 550
    assert str(error) == f"{NAME}: download failed: HTTP Error {code}: {reason}"
    assert isinstance(error.__cause__, urllib.error.HTTPError)


def test_the_run_s_refusal_now_waits(monkeypatch, tmp_path):
    # run 52125875535: three 503s at once ended the job; to v1.1146 the third raised, from v1.1147 the fourth attempt
    # follows 10, 20 and 40 seconds of waiting and keeps the file
    calls = fetched(monkeypatch, tmp_path, [http_error(503) for _ in range(3)])
    assert calls == expected([10, 20, 40])


@pytest.mark.parametrize("retry_after", ["60", "3600"])
def test_twelve_refusals_asking_the_cap_wait_660_seconds(monkeypatch, tmp_path, retry_after):
    calls, error = failed(monkeypatch, tmp_path, [http_error(503, retry_after) for _ in range(12)])
    assert calls == expected([60] * 11) and calls.count("open") == 12
    assert sum(seconds for kind, seconds in calls[1::2]) == 660 == (load().REFUSED_ATTEMPTS - 1) * load().WAIT_CAP
    assert str(error) == f"{NAME}: download failed: HTTP Error 503: Backend.max_conn reached"


@pytest.mark.parametrize("refusals", [1, 2, 6, 11])
def test_refusals_then_a_success_keep_the_file(monkeypatch, tmp_path, refusals):
    calls = fetched(monkeypatch, tmp_path, [http_error(503) for _ in range(refusals)])
    assert calls == expected(STEPS[:refusals])


def test_a_retry_after_over_the_step_waits_as_given_up_to_the_cap(monkeypatch, tmp_path):
    calls = fetched(monkeypatch, tmp_path, [http_error(503, "45") for _ in range(3)])
    assert calls == expected([45, 45, 45])
    calls = fetched(monkeypatch, tmp_path / "hour", [http_error(429, "3600") for _ in range(2)])
    assert calls == expected([60, 60])


def test_a_retry_after_under_the_step_waits_the_step(monkeypatch, tmp_path):
    calls = fetched(monkeypatch, tmp_path, [http_error(503, "15") for _ in range(4)])
    assert calls == expected([15, 20, 40, 60])
    calls = fetched(monkeypatch, tmp_path / "zero", [http_error(429, "0") for _ in range(3)])
    assert calls == expected([10, 20, 40])  # the floor first, then the step


@pytest.mark.parametrize("failure", [TimeoutError("t"), ConnectionResetError("reset"), http_error(404), http_error(500),
                                     urllib.error.URLError("no route"), ValueError("unknown url type")],
                         ids=["timeout", "reset", "404", "500", "url-error", "value-error"])
def test_a_file_never_refused_keeps_three_attempts_at_once(monkeypatch, tmp_path, failure):
    # a ValueError is a failed download here (13.15), so it too is retried at once and raised as the OSError
    calls, error = failed(monkeypatch, tmp_path, [failure for _ in range(3)])
    assert calls == ["open", "open", "open"] and str(error).startswith(f"{NAME}: download failed: ")
    assert error.__cause__ is failure


def test_a_refusal_after_two_timeouts_raises_the_limit(monkeypatch, tmp_path):
    calls = fetched(monkeypatch, tmp_path, [TimeoutError("t"), TimeoutError("t"), http_error(503)])
    assert calls == ["open", "open", "open", ("sleep", 10), "open"]


def test_the_step_counts_refusals_not_attempts(monkeypatch, tmp_path):
    calls = fetched(monkeypatch, tmp_path, [http_error(503), ValueError("v"), http_error(429)])
    assert calls == ["open", ("sleep", 10), "open", "open", ("sleep", 20), "open"]


def test_a_refusal_then_timeouts_end_at_the_twelfth_attempt(monkeypatch, tmp_path):
    failures = [http_error(503)] + [TimeoutError("The read operation timed out") for _ in range(11)]
    calls, error = failed(monkeypatch, tmp_path, failures)
    assert calls == ["open", ("sleep", 10)] + ["open"] * 11
    assert str(error) == f"{NAME}: download failed: The read operation timed out"


def test_each_file_starts_with_three_attempts_and_the_first_step(monkeypatch, tmp_path):
    mod = load()
    names = ["data/ledger/a.jsonl", "data/ledger/b.jsonl", "config/ledger/c.json"]
    monkeypatch.setattr(mod, "FILES", {n: (len(BODY), hashlib.sha256(BODY).hexdigest()) for n in names})
    plan = {"data/ledger/a.jsonl": [http_error(503) for _ in range(3)], "data/ledger/b.jsonl": [http_error(429)],
            "config/ledger/c.json": [TimeoutError("t") for _ in range(3)]}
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
    cache = tmp_path / "cache"
    with pytest.raises(OSError) as info:
        mod.fetch(cache)
    assert str(info.value) == "config/ledger/c.json: download failed: t"
    a, b, c = names
    assert calls == [a, ("sleep", 10), a, ("sleep", 20), a, ("sleep", 40), a, b, ("sleep", 10), b, c, c, c]
    assert sorted(p.name for p in cache.iterdir()) == ["a.jsonl", "b.jsonl"]


def test_six_files_each_served_on_the_twelfth_attempt_wait_3960_seconds(monkeypatch, tmp_path):
    # review iter-1142 should-fix 1: the most the six pinned files can wait; the first file refused twelve times
    # would end the fetch after its own 660 s instead
    mod = load()
    names = list(mod.FILES)
    assert len(names) == 6
    monkeypatch.setattr(mod, "FILES", {n: (len(BODY), hashlib.sha256(BODY).hexdigest()) for n in names})
    plan = {n: [http_error(503, "60") for _ in range(11)] for n in names}
    calls = []

    def urlopen(target, timeout=None):
        name = target[len(mod.BASE_URL):]
        calls.append(name)
        if plan[name]:
            raise plan[name].pop(0)
        return io.BytesIO(BODY)

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(time, "sleep", lambda seconds: calls.append(("sleep", seconds)))
    assert mod.fetch(tmp_path / "cache") == tmp_path / "cache"
    sleeps = [c[1] for c in calls if isinstance(c, tuple)]
    assert sleeps == [60] * 66 and sum(sleeps) == 3960 and len(calls) - len(sleeps) == 72


def test_a_verify_failure_is_still_not_retried(monkeypatch, tmp_path):
    mod, calls, dest = run(monkeypatch, tmp_path, [http_error(503)])
    monkeypatch.setattr(mod, "FILES", {NAME: (len(BODY), "0" * 64)})
    with pytest.raises(ValueError, match=r"sha256 [0-9a-f]{64}, expected 0{64}$"):
        mod.fetch(tmp_path / "cache")
    assert calls == ["open", ("sleep", 10), "open"] and not dest.exists()
    assert not list((tmp_path / "cache").rglob("*.part"))


def test_wait_s_matches_12_16_and_12_14_and_the_eight_functions_are_unchanged():
    mod, tau2, lcb = load(), load(TAU2, "ledger_v1_1147_tau2_wait"), load(LCB, "ledger_v1_1147_lcb_wait")
    for code in (429, 503, 404, 500):
        for header in (None, "0", "7", "17", "61", "0060", " 9 ", "x", "1" * 5000):
            exc = http_error(code, header)
            assert mod._wait_s(exc) == tau2._wait_s(exc) == lcb._wait_s(exc), (code, header)
    for exc in (TimeoutError("t"), urllib.error.URLError("x"), ConnectionResetError("r"), ValueError("v")):
        assert mod._wait_s(exc) is None
    bare = urllib.error.HTTPError("https://example.invalid/x", 503, "Backend.max_conn reached", None, None)
    bare.close()  # row RW1, as http_error's
    assert mod._wait_s(bare) == tau2._wait_s(bare) == lcb._wait_s(bare) == 10  # review iter-1142 nit 3: no headers
    for path in EIGHT:
        text = (ROOT / path).read_text(encoding="utf-8")
        assert "ATTEMPTS = 3" in text and "REFUSED_ATTEMPTS" not in text and "_wait_s" not in text, path


def test_fetch_and_the_helper_say_so():
    mod = load()
    doc = " ".join(mod.fetch.__doc__.split())
    for words in ("12.13 v1.406", "a ValueError included", "v1.1147", "row CI38h", "REFUSED_ATTEMPTS",
                  "WAIT_DEFAULT * 2 ** (k - 1)", "WAIT_CAP", "12.14 and 12.16", "the last attempt never waits"):
        assert words in doc, words
    helper = " ".join(mod._wait_s.__doc__.split())
    for words in ("13.15 v1.1147", "429 or 503", "Retry-After", "WAIT_CAP", "WAIT_DEFAULT", "None"):
        assert words in helper, words


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _section(number):
    lines = _lines()
    start = next(i for i, line in enumerate(lines) if line.startswith(f"### {number} "))
    end = next(i for i in range(start + 1, len(lines)) if lines[i].startswith("### "))
    return lines[start:end]


def _no_dash(text):
    return not any(d in text for d in NO_DASH)


WAITS = ("- Waits (v1.1147, row CI38h, fix CI: `evidence` run 52125875535): `fetch` waits as 12.16's does from v1.1142. "
         "After an attempt but the last raises `urllib.error.HTTPError` with code 429 or 503 it sleeps the larger of "
         "`_wait_s(exc)` (the `Retry-After` seconds if the header is digits alone, at least `WAIT_DEFAULT = 10` and at "
         "most `WAIT_CAP = 60`, else 10) and, after the file's k-th refusal, `min(WAIT_DEFAULT * 2 ** (k - 1), "
         "WAIT_CAP)`, and a file's first refusal raises its attempts from `ATTEMPTS = 3` to `REFUSED_ATTEMPTS = 12`: "
         "10, 20, 40 and then 60 seconds, 550 s per file, or 660 at most when `Retry-After` asks more, so 3,960 s at "
         "most for the six `FILES`, reached when each is served on its twelfth attempt, in the job's 120 minutes with "
         "the waits of 12.14 and 12.16. Any other error, a `ValueError` included, is still retried at once "
         "and raised as the `OSError` naming the path, and the last attempt never waits. Why: in that run the script "
         "stopped 1.904 s after it started on `data/ledger/single.jsonl: download failed: HTTP Error 503: "
         "Backend.max_conn reached`, three attempts at once.")


def test_13_15_states_the_waits_after_the_script_bullet_within_its_cap():
    body = _section("13.15")
    at = next(i for i, line in enumerate(body) if line.startswith("- The script, standard library only and outside "))
    assert body[at + 1] == WAITS and sum(line.startswith("- Waits (") for line in body) == 1
    assert "a download error is an `OSError` naming the path" in body[at]
    assert _no_dash(WAITS) and len(("\n".join(body) + "\n").encode("utf-8")) <= 15_000  # tests/test_design_budget.py
    mod = load()
    for name in ("WAIT_DEFAULT", "WAIT_CAP", "ATTEMPTS", "REFUSED_ATTEMPTS"):
        assert f"`{name} = {getattr(mod, name)}`" in WAITS, name
    waits = [max(mod.WAIT_DEFAULT, min(mod.WAIT_DEFAULT * 2 ** (k - 1), mod.WAIT_CAP)) for k in range(1, mod.REFUSED_ATTEMPTS)]
    assert waits[:4] == [10, 20, 40, 60] and sum(waits) == 550 and "550 s per file" in WAITS
    most = (mod.REFUSED_ATTEMPTS - 1) * mod.WAIT_CAP
    assert most == 660 and "or 660 at most when `Retry-After` asks more" in WAITS
    # review iter-1142 should-fix 1: a file refused on all twelve attempts ends the fetch, so 3,960 s is reached by six
    # files each served on its twelfth attempt (test_six_files_each_served_on_the_twelfth_attempt_wait_3960_seconds)
    assert len(mod.FILES) == 6 and 6 * most == 3960
    assert "so 3,960 s at most for the six `FILES`, reached when each is served on its twelfth attempt" in WAITS
    assert "in the job's 120 minutes with the waits of 12.14 and 12.16" in WAITS  # review iter-1142 nit 1
    assert "refused on every attempt" not in WAITS


def test_12_16_counts_eight_other_functions_and_12_13_is_unchanged():
    [waits] = [line for line in _section("12.16") if line.startswith("- Waits (")]
    assert "as 12.13's other eight functions do until row CI38b." in waits and "other nine" not in waits
    assert len(("\n".join(_section("12.16")) + "\n").encode("utf-8")) <= 15_000
    body = "\n".join(_section("12.13"))
    assert "v1.1147" not in body and "CI38h" not in body and "REFUSED_ATTEMPTS" not in body


LINE = ("- v1.1147 (2026-12-27): spec, code and tests (13.15, 12.16, row CI38h, fix CI: `evidence` run 52125875535). "
        "The ledger hand-off script's `fetch` waits after an HTTP 429 or 503 and gives a refused file "
        "`REFUSED_ATTEMPTS = 12` attempts with 12.14's waits, 10, 20, 40 and then 60 seconds, 550 s per file or 660 at "
        "most if `Retry-After` asks more, and 12.16 counts eight other functions that retry at once. Why: in that run "
        "three attempts at once at `data/ledger/single.jsonl` got a 503 and ended the job 1.904 s into the script.")
CLAUSE = ("v1.1147, spec, code and tests: the ledger hand-off script's `fetch` waits after an HTTP 429 or 503 and gives "
          "a refused file `REFUSED_ATTEMPTS = 12` attempts with 12.14's doubling waits, 550 s per file or 660 at most, "
          "where three attempts at once did not outlast the refusal in `evidence` run 52125875535 (row CI38h)")


def test_the_changelog_holds_v1_1147_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1147_and_the_status_line_leads_with_it until v1.1148 (row CI38i),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1147_and_its_clause_comes_second_in_the_status_line until v1.1151 (row TASK5a),
    # whose clause made v1.1147's the line's last, and
    # test_the_changelog_holds_v1_1147_and_its_clause_ends_the_status_line until v1.1152 (row RW2),
    # whose clause pushed v1.1147's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-58] == LINE
    assert line[-59].startswith("- v1.1146 (2026-12-27): ")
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
    assert sum(x.startswith("- v1.1147 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row CI38i); v1.1147, " not in status and CLAUSE not in status  # from v1.1152 (row RW2), whose clause pushed v1.1147's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row CI38g)" not in status and "; v1.1142, " not in status  # from v1.1204 (row CL1)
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
