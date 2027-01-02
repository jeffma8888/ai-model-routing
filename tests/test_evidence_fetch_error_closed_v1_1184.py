"""DESIGN 6 v1.1184 (row RW3; 6 v1.1152, 12.14, 12.16 and 13.15): the evidence scripts' `fetch` closes each
`urllib.error.HTTPError` it catches once its code, `Retry-After` field and message are read.

The tau2-bench and LiveCodeBench converters (evidence/tau2-bench/convert.py, evidence/livecodebench/convert.py) and
the ledger hand-off script (evidence/ledger-handoff/results.py) each left a caught error to the garbage collector,
which Python 3.14.4 frees with `ResourceWarning: Implicitly cleaning up <HTTPError ...>`, one for each refused
attempt. From v1.1184 each script's `_close_error` closes it once, after `_wait_s` and, on the last attempt, the
`OSError`'s message, a close that raises an `Exception` ignored; the attempts, waits and messages are unchanged.
The fakes here are built open, so tests/test_http_error_fakes_closed.py's child run fails this file should a script
leave one open. Committed ahead of the code (v1.1184 red commit).
"""

import gc
import hashlib
import importlib.util
import io
import time
import urllib.error
import urllib.request
import warnings
from pathlib import Path

import pytest

from test_http_error_fakes_closed import LEFT_OPEN, warns_when_freed_open

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
SCRIPTS = ["evidence/tau2-bench/convert.py", "evidence/livecodebench/convert.py", "evidence/ledger-handoff/results.py"]
NAME = "single.json"
BODY = b'{"a": 1}\n'
REASONS = {404: "Not Found", 429: "Too Many Requests", 503: "Backend.max_conn reached"}
FLOOR_STEPS = [10, 20, 40, 60, 60, 60, 60, 60, 60, 60, 60]  # after refusals 1 to 11 (12.14 v1.1130, 12.16, 13.15)
CLAUSE = ("v1.1184, spec, code and tests: the `fetch` of the tau2-bench, LiveCodeBench and ledger hand-off scripts "
          "closes each `HTTPError` it catches once its code, `Retry-After` field and message are read, so on Python "
          "3.14 a refused fetch leaves no error for the collector to warn of (row RW3)")
LINE = ("- v1.1184 (2026-12-31): spec, code and tests (6, row RW3). The `fetch` of evidence/tau2-bench/convert.py, "
        "evidence/livecodebench/convert.py and evidence/ledger-handoff/results.py closes each `urllib.error.HTTPError` "
        "it catches once its code, `Retry-After` field and message are read, a close that raises an `Exception` "
        "ignored, so on Python 3.14 a refused fetch leaves no error for the garbage collector to warn of; the "
        "attempts, waits and messages are unchanged.")


class Halt(BaseException):
    """A `BaseException` that is no `Exception`, private, so one that escaped would not end the session."""


class Recording(urllib.error.HTTPError):
    """An `HTTPError` with an open body that logs, once built, each read of its `code` and `headers`, its format
    (`str()`, which reads `code` again) and its `close`; its `close` may raise once it has closed the body."""

    def __init__(self, log, code, retry_after=None, close_raises=None):
        self._log = None  # building reads and sets `code` and `headers`; none of that is logged
        hdrs = {} if retry_after is None else {"Retry-After": retry_after}
        super().__init__("https://example.invalid/x", code, REASONS[code], hdrs, io.BytesIO(b"gone"))
        self._log, self._close_raises = log, close_raises

    def _note(self, event):
        if self._log is not None:
            self._log.append(event)

    @property
    def code(self):
        self._note("code")
        return self._code

    @code.setter
    def code(self, value):
        self._code = value

    @property
    def headers(self):
        self._note("headers")
        return self.hdrs

    @headers.setter
    def headers(self, value):
        self.hdrs = value

    def __str__(self):
        self._note("format")
        return super().__str__()

    def close(self):
        self._note("close")
        super().close()
        if self._close_raises is not None:
            raise self._close_raises


def load(path):
    spec = importlib.util.spec_from_file_location("fetch_closed_v1_1184_" + path.split("/")[1].replace("-", "_"),
                                                  ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(monkeypatch, tmp_path, path, make, refused=None):
    """Run the script's `fetch` on one pinned file whose attempts each raise `make(events)`, or, from attempt
    `refused + 1`, return BODY; returns the events ("open", ("sleep", s) and a recording error's), the errors raised
    and the outcome (the folder, or the exception `fetch` raised)."""
    mod = load(path)
    monkeypatch.setattr(mod, "FILES", {NAME: (len(BODY), hashlib.sha256(BODY).hexdigest())})
    events, made = [], []

    def urlopen(url, timeout=None):
        events.append("open")
        if refused is not None and len(made) >= refused:
            return io.BytesIO(BODY)
        error = make(events)
        made.append(error)
        raise error

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(time, "sleep", lambda seconds: events.append(("sleep", seconds)))
    try:
        outcome = mod.fetch(tmp_path / "cache")
    except (Exception, Halt) as exc:
        outcome = exc
    return events, made, outcome


def plain(code, retry_after=None):
    hdrs = {} if retry_after is None else {"Retry-After": retry_after}
    return lambda events: urllib.error.HTTPError("https://example.invalid/x", code, REASONS[code], hdrs,
                                                 io.BytesIO(b"gone"))


def attempts(events):
    """The events of each attempt, split at each "open"; the sleeps after an attempt are its own."""
    out = []
    for event in events:
        if event == "open":
            out.append([])
        else:
            out[-1].append(event)
    return out


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _no_dash(text):
    return text.isascii() and "\u2013" not in text and "\u2014" not in text


def _block(start):
    lines = _lines()
    at = [i for i, x in enumerate(lines) if x.startswith(start)]
    assert len(at) == 1, start
    end = at[0] + 1
    while lines[end].startswith("  - "):
        end += 1
    return at[0], lines[at[0]:end]


@pytest.mark.parametrize("path", SCRIPTS)
@pytest.mark.parametrize("code, retry_after, count", [(404, None, 3), (429, "15", 12)], ids=["404", "429"])
def test_a_refused_fetch_leaves_no_error_open_on_an_interpreter_that_warns(monkeypatch, tmp_path, path, code,
                                                                          retry_after, count):
    if not warns_when_freed_open():
        pytest.skip("this interpreter gives no ResourceWarning for an HTTPError freed open (3.14 does)")
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        # the patches are undone before the errors are dropped, since the patched `urlopen` holds every error it
        # raised; with them in place no error is freed and the test passed whatever `fetch` did (review iter-1184
        # must-fix 1)
        with monkeypatch.context() as patches:
            events, made, outcome = run(patches, tmp_path, path, plain(code, retry_after))
        assert isinstance(outcome, OSError) and len(made) == count
        del events, made, outcome
        gc.collect()
    assert [str(w.message) for w in caught if LEFT_OPEN in str(w.message)] == []


@pytest.mark.parametrize("path", SCRIPTS)
@pytest.mark.parametrize("code, retry_after, count", [(404, None, 3), (429, "15", 12), (503, None, 12)],
                         ids=["404", "429", "503"])
def test_a_refused_fetch_closes_each_error_it_caught(monkeypatch, tmp_path, path, code, retry_after, count):
    events, made, outcome = run(monkeypatch, tmp_path, path, plain(code, retry_after))
    assert len(made) == count and all(error.fp.closed for error in made)
    assert str(outcome) == f"{NAME}: download failed: HTTP Error {code}: {REASONS[code]}"
    assert type(outcome) is OSError and outcome.__cause__ is made[-1]


@pytest.mark.parametrize("path", SCRIPTS)
@pytest.mark.parametrize("code, retry_after", [(404, None), (503, "3"), (429, "15")], ids=["404", "503", "429"])
def test_each_attempt_reads_the_error_then_closes_it_once(monkeypatch, tmp_path, path, code, retry_after):
    events, made, outcome = run(monkeypatch, tmp_path, path, lambda log: Recording(log, code, retry_after))
    steps = attempts(events)
    assert len(steps) == len(made) == (3 if code == 404 else 12)
    for k, step in enumerate(steps):
        reads = [e for e in step if e in ("code", "headers", "format")]
        assert step.count("close") == 1 and step.index("close") > max(step.index(e) for e in reads), (k, step)
        assert reads[0] == "code" and ("headers" in reads) == (code != 404), (k, step)
        assert ("format" in reads) == (k == len(steps) - 1), (k, step)  # the message on the last attempt alone
        sleeps = [e for e in step if isinstance(e, tuple)]
        assert all(step.index(s) > step.index("close") for s in sleeps), (k, step)
    sleeps = [e[1] for e in events if isinstance(e, tuple)]
    first = 15 if retry_after == "15" else 10
    assert sleeps == ([] if code == 404 else [first] + FLOOR_STEPS[1:])
    assert str(outcome) == f"{NAME}: download failed: HTTP Error {code}: {REASONS[code]}"


@pytest.mark.parametrize("path", SCRIPTS)
def test_a_file_fetched_after_refusals_keeps_its_waits_and_closes_each_refusal(monkeypatch, tmp_path, path):
    events, made, outcome = run(monkeypatch, tmp_path, path, lambda log: Recording(log, 429, "15"), refused=2)
    assert outcome == tmp_path / "cache" and (tmp_path / "cache" / NAME).read_bytes() == BODY
    assert events == ["open", "code", "headers", "headers", "close", ("sleep", 15),
                      "open", "code", "headers", "headers", "close", ("sleep", 20), "open"]
    assert all(error.fp.closed for error in made) and not list((tmp_path / "cache").glob("*.part"))


@pytest.mark.parametrize("path", SCRIPTS)
def test_a_close_that_raises_an_exception_is_ignored(monkeypatch, tmp_path, path):
    events, made, outcome = run(monkeypatch, tmp_path, path,
                                lambda log: Recording(log, 404, close_raises=OSError("close failed")))
    assert events.count("open") == 3 and events.count("close") == 3
    assert str(outcome) == f"{NAME}: download failed: HTTP Error 404: Not Found" and outcome.__cause__ is made[-1]


@pytest.mark.parametrize("path", SCRIPTS)
def test_a_close_that_raises_a_base_exception_ends_the_fetch_in_it(monkeypatch, tmp_path, path):
    events, made, outcome = run(monkeypatch, tmp_path, path, lambda log: Recording(log, 404, close_raises=Halt("stop")))
    assert type(outcome) is Halt and str(outcome) == "stop" and outcome.__context__ is made[0]
    assert events == ["open", "code", "close"] and made[0].fp.closed
    assert not list((tmp_path / "cache").glob("*.part"))


@pytest.mark.parametrize("path", SCRIPTS)
def test_a_close_that_raises_a_base_exception_on_the_last_attempt_has_the_oserror_as_its_context(monkeypatch,
                                                                                                tmp_path, path):
    # review iter-1184 should-fix 1: on the last attempt the close runs as the `OSError` is raised
    events, made, outcome = run(monkeypatch, tmp_path, path,
                                lambda log: Recording(log, 404, close_raises=Halt("last") if log.count("open") == 3
                                                      else None))
    assert type(outcome) is Halt and str(outcome) == "last" and len(made) == 3
    assert type(outcome.__context__) is OSError and outcome.__context__.__cause__ is made[-1]
    assert str(outcome.__context__) == f"{NAME}: download failed: HTTP Error 404: Not Found"
    assert events.count("close") == 3 and all(error.fp.closed for error in made)
    assert not list((tmp_path / "cache").glob("*.part"))


@pytest.mark.parametrize("path", SCRIPTS)
def test_close_error_closes_an_http_error_alone_and_ignores_a_raising_close(path):
    mod = load(path)
    calls = []

    class Other(Exception):
        def close(self):
            calls.append("close")

    assert mod._close_error(Other("x")) is None and calls == []
    assert mod._close_error(urllib.error.URLError("refused")) is None
    error = Recording(calls, 404, close_raises=ValueError("I/O operation on closed file"))
    assert mod._close_error(error) is None and calls == ["close"] and error.fp.closed


@pytest.mark.parametrize("path", SCRIPTS)
def test_each_script_closes_the_error_in_close_error_alone(path):
    text = (ROOT / path).read_text(encoding="utf-8")
    helper = text[text.index("\ndef _close_error(exc):\n"):]
    helper = helper[:helper.index("\n\n\n")]
    assert "    if isinstance(exc, urllib.error.HTTPError):\n        try:\n            exc.close()\n" in helper
    assert "        except Exception:\n            pass" in helper and "DESIGN.md 6\n    v1.1184, row RW3" in helper
    assert text.count("exc.close(") == 1 and "exc.read(" not in text
    assert text.index("\ndef _close_error(exc):\n") > text.index("\ndef _wait_s(exc):\n")


def test_design_6_holds_the_v1_1184_block_after_v1_1152s():
    lines = _lines()
    at, block = _block("- v1.1184 ")
    start, v1152 = _block("- v1.1152 ")
    # the line after the block was "- v1.882 a body cut short " until v1.1189 (row PROV1), whose block follows it
    assert at == start + len(v1152) and lines[at + len(block)].startswith("- v1.1189 the provider constructors' ")
    assert lines[at + len(block) + 6].startswith("- v1.882 a body cut short ")  # from v1.1189 (row PROV1)
    assert lines.index("## 6. Providers (`providers.py`)") < at < lines.index("## 7. Execution with fallback (`executor.py`)")
    assert block[0].startswith("- v1.1184 the evidence scripts' `HTTPError` closed once read (row RW3; 6 v1.1152, "
                               "12.14, 12.16 and 13.15): ")
    assert [x.split(":")[0] for x in block[1:]] == [
        "  - Rule", "  - Unchanged", "  - Restated", "  - Tests (tests/test_evidence_fetch_error_closed_v1_1184.py)"]
    head, rule, unchanged, restated, tests = block
    for words in ("evidence/tau2-bench/convert.py", "evidence/livecodebench/convert.py",
                  "evidence/ledger-handoff/results.py", "`ResourceWarning: Implicitly cleaning up <HTTPError ...>`",
                  "a 404 gave 3 such warnings in each script, one for each attempt, and a 429 with `Retry-After: 15` "
                  "gave 12; 3.10.20 gives none"):
        assert head.count(words) == 1, words
    for words in ("calls the error's `close()` once, in a `finally` around `_wait_s`",
                  "that attempt's close is the outer handler's", "A `close` that raises an `Exception` is ignored",
                  "ends the `fetch` in it, whose `__context__` is the error on an attempt but the last and, on the "
                  "last, the `OSError` being raised, whose `__cause__` is the error (review iter-1184 should-fix 1)",
                  "is left as it is"):
        assert rule.count(words) == 1, words
    assert "every message and its `__cause__`" in unchanged and "no module of model_routing/ changes" in unchanged
    assert "`test_each_evidence_script_named_reads_the_error_and_closes_it_once_read`" in restated
    assert "`FETCH_FAKES` names the v1.1184 file" in restated
    for words in ("records no `ResourceWarning`", "each before its one `close`",
                  "one that raises a `BaseException` of its own ending the `fetch` in it, on the first attempt with "
                  "the error as its `__context__` and on the last with the `OSError`"):
        assert tests.count(words) == 1, words
    text = "\n".join(block)
    assert _no_dash(text) and all(len(x.encode("utf-8")) <= 6000 for x in block)


def test_v1_1152s_not_in_this_version_and_tests_items_are_restated():
    _, block = _block("- v1.1152 ")
    not_in, tests = block[3], block[4]
    assert not_in.startswith("  - Not in this version: ") and tests.startswith("  - Tests (")
    assert not_in.endswith(" From v1.1184 (row RW3) this item's sentence that the three scripts leave the error to "
                           "the collector and never call its `close` holds to v1.1183 alone: from v1.1184 each closes "
                           "the error once its code, field and message are read (6 v1.1184).")
    assert tests.endswith(" From v1.1184 (row RW3) the v1.1153 file's test of the evidence scripts is named for what "
                          "it checks from then: that each script reads the error's `code` and `headers` in its "
                          "`_wait_s`, calls its `close` in its `_close_error` alone and never its `read` (6 v1.1184).")
    assert all(len(x.encode("utf-8")) <= 6000 for x in block)


def test_this_file_is_one_of_the_guards_fetch_fakes():
    import test_http_error_fakes_closed as guard
    assert Path(__file__).name in guard.FETCH_FAKES and Path(__file__).name not in guard.PROVIDER_FAKES


def test_the_changelog_holds_v1_1184_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1184_and_the_status_line_leads_with_it until v1.1185 (row COMPTOK1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1184_and_its_clause_comes_second_in_the_status_line until v1.1188 (row PAIRTOK4),
    # whose clause made v1.1184's the line's last, and
    # test_the_changelog_holds_v1_1184_and_its_clause_ends_the_status_line until v1.1189 (row PROV1),
    # whose clause pushed v1.1184's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-21] == LINE
    assert line[-22].startswith("- v1.1183 (2026-12-31): ")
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
    assert sum(x.startswith("- v1.1184 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row COMPTOK1); v1.1184, " not in status and CLAUSE not in status  # from v1.1189 (row PROV1), whose clause pushed v1.1184's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row SHOWN3)" not in status and "; v1.1179, " not in status  # from v1.1204 (row CL1)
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
