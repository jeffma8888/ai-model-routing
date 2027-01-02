"""DESIGN 6 v1.1154 (row RW2b, review iter-1149 should-fix 1, nits 1 to 4 and 6): v1.1153's parts restated in place.

Of an `HTTPError`'s own reads, `OpenAICompatibleProvider.complete` guards the body `read` (v1.1) and the `headers`
read (v1.810), each still giving the `ProviderError`, and not `code` or `reason`: one of those whose read raises ends
the call in that exception with the error closed. A `close` that raises a `BaseException` that is no `Exception`
once the build has raised ends the call in the close's. No function, message or output changes.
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
V1153 = ROOT / "tests" / "test_provider_error_closed_restated_v1_1153.py"
NO_DASH = ("\u2013", "\u2014")
END = "; earlier versions are in CHANGELOG.md)"
URL = "https://example.org/v1/chat/completions"
MESSAGES = [{"role": "user", "content": "Judge this fictional answer."}]
SCRIPTS = ["evidence/tau2-bench/convert.py", "evidence/livecodebench/convert.py", "evidence/ledger-handoff/results.py"]
CLAUSE = ("v1.1154, docs and tests: DESIGN 6's v1.1152 block says which of an `HTTPError`'s reads `complete` guards, "
          "the body and `headers`, and which it does not, `code` and `reason`, whose raising read ends the call in "
          "its exception with the error closed (row RW2b)")
LINE = ("- v1.1154 (2026-12-29): docs and tests (6, row RW2b, review iter-1149 should-fix 1, nits 1 to 4 and 6). "
        "DESIGN 6's v1.1152 block says the body read and the `headers` read are guarded and `code` and `reason` are "
        "not, a raising one ending the call in its exception with the error closed, no longer resting that on a bug "
        "propagating, and a `close` raising a `BaseException` after the build raised ends the call in it; new tests "
        "pin a raising `code`.")
# each test of the v1.1153 file and the phrase of the Tests item that names it (review iter-1149 nit 3); a Status
# test, whose name moves with each version, is matched by its prefix
NAMED = {
    "test_a_close_that_raises_an_exception_of_any_class_is_ignored":
        "a `close` that raises an `OSError`, a `ValueError` or an `Exception` class of its own, each ignored",
    "test_the_body_is_read_before_the_field_and_both_before_the_one_close":
        "an error that records its `read`, its `headers` read and its `close`, read in that order and closed once",
    "test_a_reason_whose_read_raises_ends_the_call_in_it_with_the_error_closed":
        "a `reason` whose read raises a `RuntimeError`",
    "test_a_body_read_that_raises_a_base_exception_ends_the_call_in_it_with_the_error_closed":
        "a body `read` that raises a `BaseException` of its own with and without a time left",
    "test_a_reason_whose_str_raises_still_gives_the_provider_error_with_no_reason_words":
        "a `reason` whose `str()` raises, still a `ProviderError`",
    "test_an_http_error_a_response_read_raises_gives_the_same_message_with_both_closed":
        "an `HTTPError` that a response's `read`, or with a time left its `read1`, raises",
    "test_the_v1_1152_first_test_checks_suppress_context":
        "one that the v1.1152 file's first test checks `__suppress_context__` and no `__cause__`",
    "test_this_file_is_one_of_the_guards_provider_fakes":
        "and the file is one of tests/test_http_error_fakes_closed.py's `PROVIDER_FAKES`",
    "test_design_6_restates_the_v1_1152_block_in_place": "each restated item",
    # named test_each_evidence_script_named_reads_the_error_and_never_closes_it, its phrase "one that each evidence
    # script the Not in this version item names reads the error's `code` and `headers` in its `_wait_s` and calls
    # neither its `read` nor its `close`", until v1.1184 (row RW3), which renamed it
    "test_each_evidence_script_named_reads_the_error_and_closes_it_once_read":
        "that each script reads the error's `code` and `headers` in its `_wait_s`, calls its `close` in its "
        "`_close_error` alone and never its `read`",
    "test_the_changelog_": "the CHANGELOG line and the Status line",
}


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("tests inject an opener, never the network")
    monkeypatch.setattr("urllib.request.urlopen", forbidden)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)


class Halt(BaseException):
    """A `BaseException` that is no `Exception`, private, so one that escaped would not end the session."""


class CodeRaises(HTTPError):
    """An error whose `code` raises once armed: on 3.14 building an `HTTPError` reads its `code`, so it is armed
    after it is built (review iter-1149 should-fix 1)."""

    armed = False

    @property
    def code(self):
        if self.armed:
            raise RuntimeError("no code")
        return self._code

    @code.setter
    def code(self, value):
        self._code = value


class HeadersRaise(HTTPError):
    """An error whose `headers` raises once armed."""

    armed = False

    @property
    def headers(self):
        if self.armed:
            raise RuntimeError("no headers")
        return self.hdrs

    @headers.setter
    def headers(self, value):
        self.hdrs = value


class ReasonRaisesThenCloseRaises(HTTPError):
    """An error whose `reason` raises when read, and whose `close` closes its body, then raises ``raised``."""

    @property
    def reason(self):
        raise RuntimeError("no reason")

    def close(self):
        super().close()
        raise self.raised


def provider(error):
    def opener(request, timeout):
        raise error
    return OpenAICompatibleProvider("https://example.org/v1", opener=opener)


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


def _function(text, name):
    body = text[text.index(f"def {name}("):]
    return body[:body.index("\n\n\n")] if "\n\n\n" in body else body


@pytest.mark.parametrize("time_left_s", [None, 5])
def test_a_code_whose_read_raises_ends_the_call_in_it_with_the_error_closed(time_left_s):
    error = CodeRaises(URL, 500, "server error", {}, io.BytesIO(b"b"))
    assert error.code == 500  # unarmed, it reads as built
    error.armed = True
    with pytest.raises(RuntimeError, match="^no code$") as caught:
        provider(error).complete("fiction/a", MESSAGES, 1, time_left_s=time_left_s)
    assert type(caught.value) is RuntimeError and caught.value.__context__ is error
    assert error.fp.closed


@pytest.mark.parametrize("status", [429, 503, 500])
def test_a_headers_read_that_raises_still_gives_the_provider_error_with_no_retry_time(status):
    error = HeadersRaise(URL, status, "m", {"Retry-After": "2"}, io.BytesIO(b"b"))
    error.armed = True
    with pytest.raises(ProviderError) as caught:
        provider(error).complete("fiction/a", MESSAGES, 1)
    failure = caught.value
    assert str(failure) == f"request to {URL} failed: HTTPError {status}: m: b"
    assert failure.status == status and failure.retry_after is None and error.fp.closed


def test_an_unarmed_headers_read_gives_the_retry_time():
    # the armed case above is not vacuous: the same error, unarmed, gives v1.810's seconds
    error = HeadersRaise(URL, 429, "m", {"Retry-After": "2"}, io.BytesIO(b"b"))
    with pytest.raises(ProviderError) as caught:
        provider(error).complete("fiction/a", MESSAGES, 1)
    assert caught.value.retry_after == 2.0 and error.fp.closed


def test_an_http_error_built_without_its_init_ends_the_call_in_urllibs_key_error():
    built = HTTPError(URL, 500, "server error", {}, io.BytesIO(b"b"))
    with pytest.raises(ProviderError) as control:  # built by its `__init__`, the same error reads
        provider(built).complete("fiction/a", MESSAGES, 1)
    assert str(control.value) == f"request to {URL} failed: HTTPError 500: server error: b" and built.fp.closed
    error = HTTPError.__new__(HTTPError)
    with pytest.raises(KeyError) as caught:
        provider(error).complete("fiction/a", MESSAGES, 1)
    assert type(caught.value) is KeyError and caught.value.args == ("file",)
    assert caught.value.__context__ is error


@pytest.mark.parametrize("raised, ends_in", [(Halt("close halted"), Halt), (OSError("close failed"), RuntimeError)],
                         ids=["base-exception", "os-error"])
def test_a_close_that_raises_once_the_build_has_raised(raised, ends_in):
    error = ReasonRaisesThenCloseRaises(URL, 500, "server error", {}, io.BytesIO(b"b"))
    error.raised = raised
    with pytest.raises(BaseException) as caught:
        provider(error).complete("fiction/a", MESSAGES, 1)
    assert type(caught.value) is ends_in and error.fp.closed
    if ends_in is Halt:
        assert caught.value is raised
        assert type(caught.value.__context__) is RuntimeError and str(caught.value.__context__) == "no reason"
    else:
        assert str(caught.value) == "no reason" and caught.value.__context__ is error


@pytest.mark.parametrize("path", SCRIPTS)
def test_each_evidence_script_reads_headers_only_past_the_code_return_and_formats_the_error_at_the_last_attempt(path):
    text = (ROOT / path).read_text(encoding="utf-8")
    wait = _function(text, "_wait_s")
    check = "    if not isinstance(exc, urllib.error.HTTPError) or exc.code not in (429, 503):\n        return None\n"
    assert wait.count(check) == 1 and wait.index("exc.headers") > wait.index(check) + len(check) - 1
    assert text.count("exc.headers") == wait.count("exc.headers")
    assert "download failed: {exc}" in text


def test_the_v1_1153_body_check_is_written_once():
    body = _function(V1153.read_text(encoding="utf-8"),
                     "test_a_body_read_that_raises_a_base_exception_ends_the_call_in_it_with_the_error_closed")
    assert "    assert error.fp is body and body.closed" in body.split("\n")
    asserts = [x.strip() for x in body.split("\n") if x.strip().startswith("assert ")]
    assert not any("body.closed and error.fp.closed" in x for x in asserts)
    assert "until v1.1154 (row RW2b, review iter-1149 nit 6)" in body


def test_the_tests_item_names_each_test_of_the_v1_1153_file():
    tree = ast.parse(V1153.read_text(encoding="utf-8"))
    names = [n.name for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")]
    keys = [k for k in NAMED if k != "test_the_changelog_"]
    assert sorted(x for x in names if not x.startswith("test_the_changelog_")) == sorted(keys)
    assert sum(x.startswith("test_the_changelog_") for x in names) == 1
    tests = _block()[4]
    for name, phrase in NAMED.items():
        assert phrase in tests, name


def test_this_file_is_one_of_the_guards_provider_fakes():
    tree = ast.parse((ROOT / "tests" / "test_http_error_fakes_closed.py").read_text(encoding="utf-8"))
    fakes = [ast.literal_eval(n.value) for n in tree.body
             if isinstance(n, ast.Assign) and [t.id for t in n.targets] == ["PROVIDER_FAKES"]]
    assert len(fakes) == 1 and Path(__file__).name in fakes[0]


def test_design_6_restates_v1_1153s_parts_in_place():
    block = _block()
    assert [x.split(":")[0] for x in block[1:]] == [
        "  - Rule", "  - Unchanged", "  - Not in this version", "  - Tests (tests/test_provider_error_closed_v1_1152.py)"]
    rule, _, not_in, tests = block[1:]
    assert rule.count(" From v1.1154 (row RW2b, review iter-1149 should-fix 1, nits 1 and 2) ") == 1
    for words in ("unless that `close` raises a `BaseException` that is no `Exception`, which ends it in the close's, "
                  "the build's as its `__context__` (v1.1154)",
                  "Of the error's own reads, two are guarded and two are not (v1.1154): a body `read` that raises an "
                  "`Exception` is v1.1's no body and a `headers` read that raises one is v1.810's `retry_after` None",
                  "a `code` or a `reason` whose read raises an `Exception` (a subclass's property, or urllib's own on "
                  "an error built without its `__init__`, which raises `KeyError: 'file'`) ends the call in that "
                  "exception, the error as its `__context__`",
                  "the unguarded `code` and `reason` reads are stated as the limit they are",
                  "6 v1.883 turns a clock or an opener that raises an `Exception` into a `ProviderError`",
                  "No function, message or output changes."):
        assert rule.count(words) == 1, words
    for gone in ("which 7 step 2 lets propagate",
                 "(a subclass's property, since urllib's `reason` returns the message the error was built with)"):
        assert gone not in rule, gone
    for words in ("reads its `code` in its `_wait_s` and its `headers` there only for a 429 or a 503",
                  "formats it (`{exc}`, which reads its `code` and `msg`) once the last attempt fails",
                  "(the `headers` and format reads as v1.1154 restates them, row RW2b, review iter-1149 nit 4)",
                  "never calls its `close`"):
        assert not_in.count(words) == 1, words
    assert "reads its `code` and `headers` in its `_wait_s`, never its body" not in not_in
    assert tests.count(" From v1.1154 (row RW2b, review iter-1149 nit 3) ") == 1
    for words in ("tests/test_provider_error_reads_v1_1154.py holds:", "armed once the error is built",
                  "its body check is written once (nit 6)"):
        assert tests.count(words) == 1, words
    text = "\n".join(block)
    assert _no_dash(text) and text.isascii() and all(len(x.encode("utf-8")) <= 6000 for x in block)


def test_the_changelog_holds_v1_1154_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1154_and_the_status_line_leads_with_it until v1.1155 (row TIER1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1154_and_its_clause_comes_second_in_the_status_line until v1.1158 (row WIL1),
    # whose clause made v1.1154's the line's last, and
    # test_the_changelog_holds_v1_1154_and_its_clause_ends_the_status_line until v1.1159 (row OUTC2),
    # whose clause pushed v1.1154's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-51] == LINE
    assert line[-52].startswith("- v1.1153 (2026-12-29): ")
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
    assert sum(x.startswith("- v1.1154 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row TIER1); v1.1154, " not in status and CLAUSE not in status  # from v1.1159 (row OUTC2), whose clause pushed v1.1154's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row SPLIT1a)" not in status and "; v1.1149, " not in status  # from v1.1204 (row CL1)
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
