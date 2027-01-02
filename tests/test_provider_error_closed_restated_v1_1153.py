"""DESIGN 6 v1.1153 (row RW2a, review iter-1148 fallback should-fix 1 to 4, nits 1, 2 and 4): v1.1152's block restated.

`OpenAICompatibleProvider.complete` ignores a `close` that raises an `Exception` of any class, reads the error's body
before its `Retry-After` field and both before its one `close`, and closes it in a `finally`, so an exception raised
while its `ProviderError` is built still closes the error and ends the call in that exception. A `reason` whose read
raises is not v1.1's formatting case, which still gives the `ProviderError`. No function, message or output changes.
"""

import ast
import io
from pathlib import Path
from urllib.error import HTTPError

import pytest

from model_routing import OpenAICompatibleProvider, ProviderError

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
END = "; earlier versions are in CHANGELOG.md)"
URL = "https://example.org/v1/chat/completions"
MESSAGES = [{"role": "user", "content": "Judge this fictional answer."}]
CLAUSE = ("v1.1153, docs and tests: DESIGN 6's v1.1152 block says the error is closed in a `finally`, so a `reason` "
          "whose read raises still ends the call in that exception with the error closed, which is not v1.1's "
          "formatting case, and names the ledger hand-off script's `fetch` beside the two converters' (row RW2a)")
LINE = ("- v1.1153 (2026-12-29): docs and tests (6, row RW2a, review iter-1148 fallback should-fix 1 to 4, nits 1, 2 "
        "and 4). DESIGN 6's v1.1152 block says the error is closed in a `finally`, so a `reason` whose read raises "
        "still ends the call in that exception with the error closed, not v1.1's formatting case, and names all three "
        "evidence scripts' `fetch`; new tests pin any `Exception` from `close` ignored, the read order and one close.")


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("tests inject an opener, never the network")
    monkeypatch.setattr("urllib.request.urlopen", forbidden)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)


class OwnError(Exception):
    """An `Exception` class of the caller's own, neither an `OSError` nor a `ValueError`."""


class Halt(BaseException):
    """A `BaseException` that is no `Exception`, private, so one that escaped would not end the session."""


class CloseFails(HTTPError):
    """An error whose `close` closes its body, then raises the instance's ``raised``."""

    def close(self):
        super().close()
        raise self.raised


class Recording(HTTPError):
    """An error that records each read of its body, each read of its `headers` and each `close`, once built."""

    def __init__(self, *args):
        self.events = None
        super().__init__(*args)
        self.events = []

    def read(self, *args):
        self.events.append("read")
        return self.fp.read(*args)

    @property
    def headers(self):
        if self.events is not None:
            self.events.append("headers")
        return self.hdrs

    @headers.setter
    def headers(self, value):
        self.hdrs = value

    def close(self):
        self.events.append("close")
        super().close()


class ReasonRaises(HTTPError):
    """An error whose `reason` raises when read; urllib's returns the message the error was built with."""

    @property
    def reason(self):
        raise RuntimeError("no reason")


class ReadHalts(io.BytesIO):
    def read(self, *args):
        raise Halt()


class Unprintable:
    def __str__(self):
        raise RuntimeError("cannot format")


class RaisingResponse(io.BytesIO):
    """A response whose `read` and `read1` raise ``error``, recording which was called."""

    def __init__(self, error):
        super().__init__(b"")
        self.error = error
        self.calls = []

    def read(self, *args):
        self.calls.append("read")
        raise self.error

    def read1(self, *args):
        self.calls.append("read1")
        raise self.error


def provider(error=None, response=None):
    def opener(request, timeout):
        if error is not None:
            raise error
        return response
    return OpenAICompatibleProvider("https://example.org/v1", opener=opener)


def refused(error, **kwargs):
    with pytest.raises(ProviderError) as caught:
        provider(error).complete("fiction/a", MESSAGES, 1, **kwargs)
    return caught.value


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _no_dash(text):
    return not any(dash in text for dash in NO_DASH)


def _block():
    lines = _lines()
    at = [i for i, x in enumerate(lines) if x.startswith("- v1.1152 ")]
    assert len(at) == 1
    end = at[0] + 1
    while lines[end].startswith("  - "):
        end += 1
    return lines[at[0]:end]


@pytest.mark.parametrize("raised", [OSError("close failed"), ValueError("I/O operation on closed file"),
                                    OwnError("close refused")], ids=["OSError", "ValueError", "own-class"])
def test_a_close_that_raises_an_exception_of_any_class_is_ignored(raised):
    error = CloseFails(URL, 429, "rate limited", {"Retry-After": "2"}, io.BytesIO(b"slow down"))
    error.raised = raised
    failure = refused(error)
    assert error.fp.closed
    assert str(failure) == f"request to {URL} failed: HTTPError 429: rate limited: slow down"
    assert failure.status == 429 and failure.retry_after == 2.0 and failure.__suppress_context__


@pytest.mark.parametrize("time_left_s", [None, 5])
def test_the_body_is_read_before_the_field_and_both_before_the_one_close(time_left_s):
    error = Recording(URL, 400, "bad request", {"Retry-After": "11"}, io.BytesIO(b'{"error": "too long"}'))
    failure = refused(error, time_left_s=time_left_s)
    assert error.events == ["read", "headers", "close"]
    assert str(failure) == f'request to {URL} failed: HTTPError 400: bad request: {{"error": "too long"}}'
    assert failure.retry_after == 11.0 and error.fp.closed


def test_a_reason_whose_read_raises_ends_the_call_in_it_with_the_error_closed():
    error = ReasonRaises(URL, 500, "server error", {}, io.BytesIO(b"b"))
    with pytest.raises(RuntimeError, match="^no reason$") as caught:
        provider(error).complete("fiction/a", MESSAGES, 1)
    assert type(caught.value) is RuntimeError and caught.value.__context__ is error
    assert error.fp.closed


@pytest.mark.parametrize("time_left_s", [None, 5])
def test_a_body_read_that_raises_a_base_exception_ends_the_call_in_it_with_the_error_closed(time_left_s):
    body = ReadHalts(b"never read")
    error = HTTPError(URL, 502, "bad gateway", {"Retry-After": "3"}, body)
    with pytest.raises(Halt):
        provider(error).complete("fiction/a", MESSAGES, 1, time_left_s=time_left_s)
    # checked body.closed and error.fp.closed until v1.1154 (row RW2b, review iter-1149 nit 6), one check written
    # twice, since the error's fp is the body
    assert error.fp is body and body.closed


def test_a_reason_whose_str_raises_still_gives_the_provider_error_with_no_reason_words():
    # v1.1's formatting case: the reason is read, and `str()` of it raises
    error = HTTPError(URL, 500, Unprintable(), {}, io.BytesIO(b"b"))
    failure = refused(error)
    assert str(failure) == f"request to {URL} failed: HTTPError 500: : b"
    assert failure.status == 500 and failure.retry_after is None and error.fp.closed


@pytest.mark.parametrize("time_left_s, method", [(None, "read"), (5, "read1")])
def test_an_http_error_a_response_read_raises_gives_the_same_message_with_both_closed(time_left_s, method):
    error = HTTPError(URL, 503, "unavailable", {"Retry-After": "4"}, io.BytesIO(b"busy"))
    response = RaisingResponse(error)
    with pytest.raises(ProviderError) as caught:
        provider(response=response).complete("fiction/a", MESSAGES, 1, time_left_s=time_left_s)
    failure = caught.value
    assert response.calls == [method]
    assert str(failure) == f"request to {URL} failed: HTTPError 503: unavailable: busy"
    assert failure.status == 503 and failure.retry_after == 4.0 and failure.__suppress_context__
    assert response.closed and error.fp.closed


def test_the_v1_1152_first_test_checks_suppress_context():
    text = (ROOT / "tests" / "test_provider_error_closed_v1_1152.py").read_text(encoding="utf-8")
    first = text[text.index("def test_an_http_error_with_a_body_is_closed_once_complete_has_raised("):]
    first = first[:first.index("\n\n\n")]
    asserts = [x.strip() for x in first.split("\n") if x.strip().startswith("assert ")]
    assert "assert failure.status == 429 and failure.retry_after == 7.0 and failure.__suppress_context__" in asserts
    assert not any("__cause__" in x for x in asserts)
    assert "until v1.1153 (row RW2a, review iter-1148 fallback nit 2)" in first


def test_this_file_is_one_of_the_guards_provider_fakes():
    tree = ast.parse((ROOT / "tests" / "test_http_error_fakes_closed.py").read_text(encoding="utf-8"))
    fakes = [ast.literal_eval(n.value) for n in tree.body
             if isinstance(n, ast.Assign) and [t.id for t in n.targets] == ["PROVIDER_FAKES"]]
    assert len(fakes) == 1 and Path(__file__).name in fakes[0]


def test_design_6_restates_the_v1_1152_block_in_place():
    block = _block()
    assert [x.split(":")[0] for x in block[1:]] == [
        "  - Rule", "  - Unchanged", "  - Not in this version", "  - Tests (tests/test_provider_error_closed_v1_1152.py)"]
    rule, _, not_in, tests = block[1:]
    assert rule.count(" From v1.1153 (row RW2a, review iter-1148 fallback should-fix 1 to 3): ") == 1
    for words in ("an `Exception` here is one of any class under it, an `OSError`, a `ValueError` or a class of the "
                  "caller's own alike",
                  "its body is read (`read`) before its field (`headers`), and both before the one `close`",
                  "the close is made in a `finally` around the build of the `ProviderError`, so an exception the "
                  "build raises still closes the error and ends the call in that exception",
                  "a `reason` whose read raises an `Exception`",
                  "a body `read` that raises a `BaseException` that is no `Exception` ends it in that one",
                  "A `reason` whose read raises is not v1.1's case of formatting the HTTP reason",
                  "`request to <url> failed: HTTPError 500: : b`",
                  "No function, message or output changes."):
        assert rule.count(words) == 1, words
    # pinned "which 7 step 2 lets propagate" until v1.1154 (row RW2b, review iter-1149 should-fix 1), whose Rule
    # no longer rests the unguarded `code` and `reason` reads on it
    assert "which 7 step 2 lets propagate" not in rule
    assert not_in.count(" From v1.1153 (row RW2a, review iter-1148 fallback should-fix 4) this names all three "
                        "such scripts: ") == 1
    for words in ("the tau2-bench and LiveCodeBench converters' `fetch` (12.14 and 12.16)",
                  "the ledger hand-off script's (13.15, evidence/ledger-handoff/results.py)",
                  "never calls its `close`"):
        assert not_in.count(words) == 1, words
    assert tests.count(" From v1.1153 (row RW2a, review iter-1148 fallback should-fix 1 to 3, nits 1, 2 and 4) ") == 1
    for words in ("its docstring test (nit 4)", "checks `__suppress_context__`",
                  "tests/test_provider_error_closed_restated_v1_1153.py holds:", "`PROVIDER_FAKES`."):
        assert tests.count(words) >= 1, words
    text = "\n".join(block)
    assert _no_dash(text) and text.isascii() and all(len(x.encode("utf-8")) <= 6000 for x in block)


@pytest.mark.parametrize("path", ["evidence/tau2-bench/convert.py", "evidence/livecodebench/convert.py",
                                  "evidence/ledger-handoff/results.py"])
def test_each_evidence_script_named_reads_the_error_and_closes_it_once_read(path):
    # named test_each_evidence_script_named_reads_the_error_and_never_closes_it until v1.1184 (row RW3), whose
    # scripts close the caught error once its code, field and message are read (6 v1.1184); by reading:
    # `_wait_s` reads `code` and `headers`, the error's `close` is called in `_close_error` alone, and its `read`
    # never (until v1.1184 no `.close(` was called on the caught exception)
    text = (ROOT / path).read_text(encoding="utf-8")
    assert "def _wait_s(exc):" in text and "exc.code not in (429, 503)" in text and "exc.headers" in text
    helper = text[text.index("\ndef _close_error(exc):\n"):]
    helper = helper[:helper.index("\n\n\n")]
    assert text.count("exc.close(") == helper.count("exc.close(") == 1 and "exc.read(" not in text
    assert text.count("_close_error(exc)") >= 2  # its definition and at least one call


def test_the_changelog_holds_v1_1153_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1153_and_the_status_line_leads_with_it until v1.1154 (row RW2b),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1153_and_its_clause_comes_second_in_the_status_line until v1.1157 (row DELEV1),
    # whose clause made v1.1153's the line's last, and
    # test_the_changelog_holds_v1_1153_and_its_clause_ends_the_status_line until v1.1158 (row WIL1),
    # whose clause pushed v1.1153's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-52] == LINE
    assert line[-53].startswith("- v1.1152 (2026-12-29): ")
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
    assert sum(x.startswith("- v1.1153 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row RW2b); v1.1153, " not in status and CLAUSE not in status  # from v1.1158 (row WIL1), whose clause pushed v1.1153's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row CI38i)" not in status and "; v1.1148, " not in status  # from v1.1204 (row CL1)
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
