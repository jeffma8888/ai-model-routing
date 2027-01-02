"""DESIGN 6 v1.1152 (row RW2): `OpenAICompatibleProvider.complete` closes an `HTTPError` once it has read it.

`complete` builds its `ProviderError` from the error's status, reason, body snippet and `Retry-After` field, then
calls the error's `close()`, whatever the body read gave, ignoring a `close` that raises an `Exception`, so on
Python 3.14 a refused call leaves no `HTTPError` for the garbage collector to warn of as it frees it.
"""

import gc
import io
import warnings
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
LEFT_OPEN = "Implicitly cleaning up <HTTPError"
CLAUSE = ("v1.1152, spec, code and tests: `OpenAICompatibleProvider.complete` closes an `HTTPError` once it has built "
          "its `ProviderError` from it, so on Python 3.14 a refused call leaves no error for the garbage collector to "
          "warn of as it frees it (row RW2)")
LINE = ("- v1.1152 (2026-12-29): spec, code and tests (6, row RW2). `OpenAICompatibleProvider.complete` closes an "
        "`urllib.error.HTTPError` once it has built its `ProviderError` from the error's status, reason, body and "
        "`Retry-After` field, whatever the body read gave, ignoring a `close` that raises an `Exception`; every "
        "message, `status` and `retry_after` is unchanged. Why: it never closed the error, so on Python 3.14 the "
        "garbage collector warned `ResourceWarning: Implicitly cleaning up <HTTPError ...>` once per refused call.")


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("tests inject an opener, never the network")
    monkeypatch.setattr("urllib.request.urlopen", forbidden)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)


class ReadFails(io.BytesIO):
    """A body whose read raises, as a connection reset while the error body arrives does."""

    def read(self, *args):
        raise OSError("connection reset by peer")


class CloseFails(HTTPError):
    """An error whose `close` closes its body, then raises ``raised``."""

    raised = OSError("close failed")

    def close(self):
        super().close()
        raise self.raised


class CloseInterrupted(CloseFails):
    raised = KeyboardInterrupt()


def refused(error, **kwargs):
    """The `ProviderError` `complete` raises when its opener raises ``error``."""
    def opener(request, timeout):
        raise error
    provider = OpenAICompatibleProvider("https://example.org/v1", opener=opener)
    with pytest.raises(ProviderError) as caught:
        provider.complete("fiction/a", MESSAGES, 1, **kwargs)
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


@pytest.mark.parametrize("time_left_s", [None, 5])
def test_an_http_error_with_a_body_is_closed_once_complete_has_raised(time_left_s):
    error = HTTPError(URL, 429, "rate limited", {"Retry-After": "7"}, io.BytesIO(b"slow down"))
    failure = refused(error, time_left_s=time_left_s)
    assert error.fp.closed
    assert str(failure) == f"request to {URL} failed: HTTPError 429: rate limited: slow down"
    # checked failure.__cause__ is None until v1.1153 (row RW2a, review iter-1148 fallback nit 2), which holds
    # with or without `from None`; only `raise ... from None` sets __suppress_context__
    assert failure.status == 429 and failure.retry_after == 7.0 and failure.__suppress_context__


@pytest.mark.parametrize("time_left_s", [None, 5])
@pytest.mark.parametrize("body", [b"", None])
def test_an_http_error_with_an_empty_body_or_none_is_closed(body, time_left_s):
    error = HTTPError(URL, 503, "unavailable", {}, None if body is None else io.BytesIO(body))
    failure = refused(error, time_left_s=time_left_s)
    assert error.fp.closed
    assert str(failure) == f"request to {URL} failed: HTTPError 503: unavailable"
    assert failure.status == 503 and failure.retry_after is None


@pytest.mark.parametrize("time_left_s", [None, 5])
def test_an_http_error_whose_body_read_raises_is_closed_and_shows_no_body(time_left_s):
    body = ReadFails(b"never read")
    error = HTTPError(URL, 502, "bad gateway", {"Retry-After": "3"}, body)
    failure = refused(error, time_left_s=time_left_s)
    assert body.closed and error.fp.closed
    assert str(failure) == f"request to {URL} failed: HTTPError 502: bad gateway"
    assert failure.status == 502 and failure.retry_after == 3.0


def test_the_body_and_the_field_are_read_before_the_error_is_closed():
    # a body read after the close would raise ValueError and read as no body, and the snippet would be lost
    error = HTTPError(URL, 400, "bad request", {"Retry-After": "11"}, io.BytesIO(b'{"error": "too long"}'))
    failure = refused(error)
    assert str(failure).endswith(': HTTPError 400: bad request: {"error": "too long"}')
    assert failure.retry_after == 11.0 and error.fp.closed


def test_an_http_error_whose_close_raises_an_exception_still_gives_its_provider_error():
    error = CloseFails(URL, 429, "rate limited", {"Retry-After": "2"}, io.BytesIO(b"slow down"))
    failure = refused(error)
    assert error.fp.closed
    assert str(failure) == f"request to {URL} failed: HTTPError 429: rate limited: slow down"
    assert failure.status == 429 and failure.retry_after == 2.0
    assert failure.__cause__ is None and failure.__suppress_context__


def test_an_http_error_whose_close_raises_keyboard_interrupt_ends_the_call_in_it():
    error = CloseInterrupted(URL, 429, "rate limited", {}, io.BytesIO(b"slow down"))

    def opener(request, timeout):
        raise error
    provider = OpenAICompatibleProvider("https://example.org/v1", opener=opener)
    with pytest.raises(KeyboardInterrupt):
        provider.complete("fiction/a", MESSAGES, 1)
    assert error.fp.closed


def test_a_refused_call_leaves_no_http_error_for_the_collector_to_warn_of():
    gc.collect()  # earlier tests' garbage is not this record's
    with warnings.catch_warnings(record=True) as probe:
        warnings.simplefilter("always")
        HTTPError(URL, 503, "probe", {}, None)
        gc.collect()
    if not any(issubclass(w.category, ResourceWarning) and LEFT_OPEN in str(w.message) for w in probe):
        pytest.skip("this interpreter gives no ResourceWarning for an HTTPError freed open (3.14 does)")

    def opener(request, timeout):
        raise HTTPError(request.full_url, 503, "Backend.max_conn reached", {}, io.BytesIO(b"busy"))
    provider = OpenAICompatibleProvider("https://example.org/v1", opener=opener)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        for _ in range(3):
            with pytest.raises(ProviderError):
                provider.complete("fiction/a", MESSAGES, 1)
        gc.collect()
    assert [str(w.message) for w in caught if LEFT_OPEN in str(w.message)] == []


def test_design_6_states_the_v1_1152_rule():
    block = _block()
    lines = _lines()
    at = lines.index(block[0])
    assert lines[at - 1].startswith("  - Tests (tests/test_provider_case_redaction.py): ")
    assert lines[at - 2].startswith("- v1.881 every form of a redacted value ")
    # the line after the block was "- v1.882 a body cut short " until v1.1184 (row RW3), whose block follows it
    assert lines[at + len(block)].startswith("- v1.1184 the evidence scripts' `HTTPError` closed once read ")
    # v1.1189's block (row PROV1) follows v1.1184's, so v1.882 is six further from v1.1189
    assert lines[at + len(block) + 5].startswith("- v1.1189 the provider constructors' ")  # from v1.1189 (row PROV1)
    assert lines[at + len(block) + 11].startswith("- v1.882 a body cut short ")  # from v1.1189 (row PROV1)
    six = lines.index("## 6. Providers (`providers.py`)")
    assert six < at < lines.index("## 7. Execution with fallback (`executor.py`)")
    text = "\n".join(block)
    assert block[0].startswith("- v1.1152 an `HTTPError` closed once read (row RW2; 6 v1.1, v1.810 and v1.881): ")
    assert [x.split(":")[0] for x in block[1:]] == [
        "  - Rule", "  - Unchanged", "  - Not in this version", "  - Tests (tests/test_provider_error_closed_v1_1152.py)"]
    for words in ("the error's `close()` is called once, after the body read and the field read",
                  "A `close` that raises an `Exception` is ignored",
                  "one that raises another `BaseException`, `KeyboardInterrupt` say, ends the call in it",
                  "`ResourceWarning: Implicitly cleaning up <HTTPError ...>`",
                  "3.10.20 to 3.13.0 give no such warning",
                  "`LIBRARY_LEAKS` is empty"):
        assert text.count(words) == 1, words
    assert _no_dash(text) and text.isascii() and all(len(x.encode("utf-8")) <= 6000 for x in block)


def test_the_providers_docstring_says_the_error_is_closed():
    doc = OpenAICompatibleProvider.complete.__doc__
    assert "is closed once its ``ProviderError`` is built (DESIGN 6 v1.1152)" in doc


def test_the_changelog_holds_v1_1152_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1152_and_the_status_line_leads_with_it until v1.1153 (row RW2a),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1152_and_its_clause_comes_second_in_the_status_line until v1.1156 (row TASKTOK1),
    # whose clause made v1.1152's the line's last, and
    # test_the_changelog_holds_v1_1152_and_its_clause_ends_the_status_line until v1.1157 (row DELEV1),
    # whose clause pushed v1.1152's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-53] == LINE
    assert line[-54].startswith("- v1.1151 (2026-12-28): ")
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
    assert sum(x.startswith("- v1.1152 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row RW2a); v1.1152, " not in status and CLAUSE not in status  # from v1.1157 (row DELEV1), whose clause pushed v1.1152's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row CI38h)" not in status and "; v1.1147, " not in status  # from v1.1204 (row CL1)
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
