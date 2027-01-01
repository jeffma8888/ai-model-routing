"""DESIGN 6 v1.882 (row T128, review iter-793 should-fix 1): a body cut short of its length, with a time left.

With a time left, once a chunk read returns no bytes while the response's `length` is an int (never a bool) above 0,
as an `http.client.HTTPResponse` leaves it when its socket closes before the `Content-Length` it sent has arrived,
`OpenAICompatibleProvider.complete` raises `http.client.IncompleteRead(<the body bytes read>, <that length>)`, the
exception v1.878's one `read()` raises for the same body, so the message is the same with a time left as without. A
response with no such `length` ends its read as v1.879 ends it. A chunked body cut short before a size line that reads
as 0 keeps the counts http.client writes for the `read1` that meets the cut, which differ from those of v1.878's
`read()` once a chunk was read whole; a cut at or after such a line raises on neither path. The spec states both.
"""

import http.client
import io
import json
from pathlib import Path

import pytest
from model_routing import OpenAICompatibleProvider, ProviderError

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://example.org/v1"
URL = "https://example.org/v1/chat/completions"
MESSAGES = [{"role": "user", "content": "Judge this fictional answer."}]
BODY = json.dumps({"choices": [{"message": {"content": "fine"}}],
                   "usage": {"prompt_tokens": 3, "completion_tokens": 2}}).encode("utf-8")
LENGTH_HEAD = (b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: "
               + str(len(BODY)).encode("ascii") + b"\r\n\r\n")
CHUNKED_HEAD = b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nTransfer-Encoding: chunked\r\n\r\n"
CLOSE_HEAD = b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nConnection: close\r\n\r\n"
NO_DASH = ("\u2013", "\u2014")


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("tests inject an opener, never the network")
    monkeypatch.setattr("urllib.request.urlopen", forbidden)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)


class Clock:
    """A fake clock: ``now`` moves only when a stream moves it; ``reads`` counts the calls."""

    def __init__(self):
        self.now, self.reads = 0.0, 0

    def __call__(self):
        self.reads += 1
        return self.now


class Trickle(io.RawIOBase):
    """A socket stream whose bytes arrive one piece per read, then end; each read moves ``clock`` by ``step``."""

    def __init__(self, pieces, clock=None, step=0.0):
        self.pieces, self.clock, self.step, self.reads = list(pieces), clock, step, 0

    def readable(self):
        return True

    def readinto(self, buffer):
        self.reads += 1
        if self.clock is not None:
            self.clock.now += self.step
        if not self.pieces:
            return 0
        piece = self.pieces.pop(0)
        buffer[:len(piece)] = piece
        return len(piece)


class Socket:
    def __init__(self, stream):
        self.stream = stream

    def makefile(self, mode, *args, **kwargs):
        assert mode == "rb"
        return io.BufferedReader(self.stream)


def real(pieces, clock=None, step=0.0):
    """A provider whose opener gives a real ``http.client.HTTPResponse`` over a fresh ``Trickle`` of ``pieces``."""
    def opener(request, timeout):
        response = http.client.HTTPResponse(Socket(Trickle(pieces, clock, step)))
        response.begin()
        return response
    if clock is None:
        return OpenAICompatibleProvider(BASE, opener=opener)
    return OpenAICompatibleProvider(BASE, opener=opener, clock=clock)


def outcome(provider, **kwargs):
    """The completion's text, or the ``ProviderError``'s message, status and retry time."""
    try:
        return provider.complete("fiction/a", MESSAGES, 30, **kwargs).text
    except ProviderError as error:
        return str(error), error.status, error.retry_after


def both(pieces):
    """The outcome without a time left, then with one far off."""
    return outcome(real(pieces)), outcome(real(pieces), time_left_s=60.0)


def short(read):
    return (f"request to {URL} failed: IncompleteRead: IncompleteRead({read} bytes read, "
            f"{len(BODY) - read} more expected)", None, None)


def pieces_of(data, size):
    return [data[i:i + size] for i in range(0, len(data), size)]


# a body cut short of its Content-Length

@pytest.mark.parametrize("read", [0, 1, 40, 101])
@pytest.mark.parametrize("form", ["one piece", "pieces of 20", "with the head"])
def test_a_body_cut_short_of_its_length_gives_one_message_with_and_without_a_time_left(read, form):
    sent = BODY[:read]
    if form == "one piece":
        pieces = [LENGTH_HEAD] + ([sent] if sent else [])
    elif form == "pieces of 20":
        pieces = [LENGTH_HEAD] + pieces_of(sent, 20)
    else:
        pieces = [LENGTH_HEAD + sent]
    plain, timed = both(pieces)
    assert plain == timed == short(read)


def test_v1_879_parsed_the_bytes_read_where_v1_882_names_the_bytes_expected():
    # review iter-793 should-fix 1's case: 40 of the body's bytes sent, then the socket closes
    plain, timed = both([LENGTH_HEAD, BODY[:20], BODY[20:40]])
    assert timed == plain == (f"request to {URL} failed: IncompleteRead: IncompleteRead(40 bytes read, "
                              f"{len(BODY) - 40} more expected)", None, None)
    assert not timed[0].startswith("unparseable response")


@pytest.mark.parametrize("form", ["one piece", "pieces of 20", "with the head"])
def test_a_whole_body_with_its_length_gives_the_completion_with_and_without_a_time_left(form):
    pieces = {"one piece": [LENGTH_HEAD, BODY], "pieces of 20": [LENGTH_HEAD] + pieces_of(BODY, 20),
              "with the head": [LENGTH_HEAD + BODY]}[form]
    assert both(pieces) == ("fine", "fine")


@pytest.mark.parametrize("read", [40, len(BODY)])
def test_a_body_sent_without_a_length_ends_at_the_close_as_v1_879_ends_it(read):
    plain, timed = both([CLOSE_HEAD] + pieces_of(BODY[:read], 20))
    assert plain == timed
    if read == len(BODY):
        assert timed == "fine"
    else:
        assert timed[0].startswith(f"unparseable response from {URL}: JSONDecodeError: ")


def test_the_time_left_reached_before_the_cut_gives_the_v1_879_stop():
    # the head arrives at 1 s, the body's pieces at 2 and 3 s; the cut would come after a third piece
    clock = Clock()
    provider = real([LENGTH_HEAD] + pieces_of(BODY[:60], 20), clock, step=1.0)
    assert outcome(provider, time_left_s=2.5) == (f"request to {URL} ran out of its time left of 2.5 s after 40 "
                                                  f"body bytes", None, None)


def test_the_clock_is_read_as_v1_879_reads_it_when_the_body_is_cut():
    # once before the opener, once it returns, and after each of the two pieces; none after the empty read
    clock = Clock()
    assert outcome(real([LENGTH_HEAD, BODY[:20], BODY[20:40]], clock), time_left_s=60.0) == short(40)
    assert clock.reads == 4


# the rule on a response's length

class Fake:
    """A response with ``read1`` and ``read`` whose body is ``pieces``, with a ``length`` when one is given."""

    def __init__(self, pieces, **length):
        self.pieces = list(pieces)
        self.__dict__.update(length)

    def read1(self, n):
        return self.pieces.pop(0) if self.pieces else b""

    def read(self, *args):
        whole, self.pieces = b"".join(self.pieces), []
        return whole

    def close(self):
        pass


def fake(**length):
    return OpenAICompatibleProvider(BASE, opener=lambda request, timeout: Fake(pieces_of(BODY, 30), **length),
                                    clock=Clock())


@pytest.mark.parametrize("length", [{}, {"length": None}, {"length": 0}, {"length": True}, {"length": False},
                                    {"length": 5.0}, {"length": "5"}, {"length": -1}])
def test_a_response_without_an_int_length_above_0_ends_its_read_as_v1_879_does(length):
    assert outcome(fake(**length), time_left_s=60.0) == "fine"


@pytest.mark.parametrize("left", [1, 62, 10**6])
def test_an_int_length_above_0_at_the_empty_read_raises_the_incomplete_read(left):
    assert outcome(fake(length=left), time_left_s=60.0) == (
        f"request to {URL} failed: IncompleteRead: IncompleteRead({len(BODY)} bytes read, {left} more expected)",
        None, None)


class Unread(Fake):
    """A ``Fake`` whose ``length`` fails the test when it is read."""

    @property
    def length(self):
        raise AssertionError("the length is read only with a time left")


def test_without_a_time_left_the_length_is_never_read():
    # v1.881's one read() (review iter-796 nit 1: a length that raises when read, so a read and discard fails too)
    for kwargs in ({}, {"time_left_s": None}):
        provider = OpenAICompatibleProvider(BASE, opener=lambda request, timeout: Unread(pieces_of(BODY, 30)))
        assert outcome(provider, **kwargs) == "fine"


# a chunked body cut short: the counts differ, as stated

FIRST, SECOND = BODY[:30], BODY[30:]


def chunk(data):
    return f"{len(data):x}\r\n".encode("ascii") + data


@pytest.mark.parametrize("where, pieces, counts", [
    ("in a chunk's data", [chunk(FIRST) + b"\r\n", chunk(SECOND)[:-62]], "0 bytes read"),
    ("in its closing CRLF, none of it sent", [chunk(FIRST)], "0 bytes read, 2 more expected"),
    ("in its closing CRLF, half of it sent", [chunk(FIRST) + b"\r"], "1 bytes read, 1 more expected"),
    ("before its next size line", [chunk(FIRST) + b"\r\n"], "0 bytes read"),
])
def test_a_chunked_body_cut_short_keeps_the_counts_http_client_writes(where, pieces, counts):
    plain, timed = both([CHUNKED_HEAD] + pieces)
    failed = f"request to {URL} failed: IncompleteRead: IncompleteRead("
    # v1.878's read() counts the bytes of the chunks read whole before the cut and names none expected
    assert plain == (failed + f"{len(FIRST)} bytes read)", None, None), where
    # the read1 that meets the cut counts only what that one read got
    assert timed == (failed + counts + ")", None, None), where


def test_a_whole_chunked_body_gives_the_completion_with_and_without_a_time_left():
    pieces = [CHUNKED_HEAD, chunk(FIRST) + b"\r\n", chunk(SECOND) + b"\r\n0\r\n\r\n"]
    assert both(pieces) == ("fine", "fine")


@pytest.mark.parametrize("where, pieces", [
    ("before the first size line", []),
    ("in the first size line", [b"1"]),
    ("in the first chunk's data", [chunk(FIRST)[:-10]]),
])
def test_a_chunked_cut_before_any_whole_chunk_gives_one_text_on_both_paths(where, pieces):
    # review iter-796 must-fix 1: with no chunk read whole, both counts are 0 bytes read
    plain, timed = both([CHUNKED_HEAD] + pieces)
    assert plain == timed == (f"request to {URL} failed: IncompleteRead: IncompleteRead(0 bytes read)", None, None), where


WHOLE_CHUNKS = chunk(FIRST) + b"\r\n" + chunk(SECOND) + b"\r\n"


@pytest.mark.parametrize("tail", [b"0", b"0\r", b"0\r\n", b"0\r\nX-Note: a", b"0\r\nX-Note: a\r\n"])
def test_a_chunked_cut_at_the_last_size_line_or_in_its_trailers_gives_the_completion_on_both_paths(tail):
    # review iter-796 must-fix 1: http.client takes a size line that reads as 0 as the last one and reads its
    # trailer lines up to the close, so neither path raises
    assert both([CHUNKED_HEAD, WHOLE_CHUNKS + tail]) == ("fine", "fine")


def test_a_chunked_cut_after_a_size_lines_leading_zeros_gives_one_result_on_both_paths():
    # a size line `0048` cut after `00` reads as 0: both paths return the first chunk alone, which does not parse
    plain, timed = both([CHUNKED_HEAD, chunk(FIRST) + b"\r\n00"])
    assert plain == timed and plain[0].startswith(f"unparseable response from {URL}: JSONDecodeError: ")


def test_a_chunked_cut_before_the_last_size_line_keeps_its_counts():
    # both chunks read whole, then the close: v1.878 counts them, the read1 that meets the cut counts none
    plain, timed = both([CHUNKED_HEAD, WHOLE_CHUNKS])
    failed = f"request to {URL} failed: IncompleteRead: IncompleteRead("
    assert plain == (failed + f"{len(BODY)} bytes read)", None, None)
    assert timed == (failed + "0 bytes read)", None, None)


# the spec

def test_design_6_states_v1_882_before_v1_883():
    # from v1.889 (row DOC79), whose bullet ends DESIGN 6, each line here is one further from the end
    # named test_design_6_ends_with_v1_882 until v1.883 (row T129), whose two lines follow these two
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    six = design[design.index("## 6. Providers"):design.index("## 7. ")].rstrip("\n").split("\n")
    # one further from the end of 6 from v1.937 (row REC5), whose item ends it
    assert six[-6].startswith("- v1.882 a body cut short (row T128, review iter-793 should-fix 1): with a time left, "
                              "once a chunk read returns no bytes while the response's `length` is an int (never a "
                              "bool) above 0")
    assert six[-5].startswith("  - Tests (tests/test_provider_short_body.py): ")
    # v1.1152's Tests item (row RW2), whose five lines follow v1.881's, precedes v1.882 from v1.1152, and from
    # v1.1184 v1.1184's Tests item (row RW3), whose five lines follow v1.1152's, so each line before is five further
    # and from v1.1189 v1.1189's Tests item (row PROV1), whose six lines follow v1.1184's, so each line before is
    # six further again
    assert six[-7].startswith("  - Tests (tests/test_provider_args_v1_1189.py): ")  # from v1.1189
    assert six[-13].startswith("  - Tests (tests/test_evidence_fetch_error_closed_v1_1184.py): ")  # six[-7] to v1.1188
    assert six[-18].startswith("  - Tests (tests/test_provider_error_closed_v1_1152.py): ")  # six[-12] to v1.1188
    assert six[-23].startswith("  - Tests (tests/test_provider_case_redaction.py): ")  # six[-17] to v1.1188
    assert six[-4].startswith("- v1.883 what one chunk read may wait for (row T129, ")
    bullet = "\n".join(six[-6:-4])
    assert bullet.isascii() and not any(d in bullet for d in NO_DASH)
    for words in ("raises `http.client.IncompleteRead(<the body bytes read>, <that length>)`, the exception "
                  "v1.878's `read()` raises for the same body",
                  "`request to <url> failed: IncompleteRead: IncompleteRead(<n> bytes read, <m> more expected)`",
                  "redacted by v1.1's rules, `status` and `retry_after` None",
                  "so with a time left the caller saw `unparseable response from <url>: JSONDecodeError: ...` where "
                  "without one it saw `IncompleteRead`", "this is a fix of v1.879, numbered v1.882",
                  "A response with no `length`, or with None, 0 or any other value there, ends its read as v1.879 "
                  "ends it", "keep v1.879's results, reads and clock reads",
                  "v1.878's `read()` counts the bytes of the chunks read whole before the cut and names none "
                  "expected (`IncompleteRead(30 bytes read)`)",
                  "A chunked body cut short before http.client has read a size line that reads as 0 gives",
                  "but the counts in its parenthesis may differ",
                  "`0 bytes read` when the cut falls in a chunk's data or size line or before a size line",
                  "(`0 bytes read, 2 more expected`) when the cut falls in that CRLF",
                  "So the two texts are the same when no chunk was read whole before the cut (`0 bytes read` on "
                  "both) and differ when one was",
                  "(the last chunk's `0` line, whole or cut before its CRLF, or another size line cut after its "
                  "leading zeros), or in the trailer lines after it, raises nothing on either path",
                  "the completion when those chunks are the whole body (review iter-796 must-fix 1)",
                  "so the difference is stated, not changed", "Without a time left the adapter is v1.881's"):
        assert bullet.count(words) == 1, words
    assert all(len(line.encode("utf-8")) <= 6_000 for line in six[-6:-4])
    # v1.879's sub-bullet points here, so it reads true as written
    lines = design.split("\n")
    at = [line for line in lines if line.startswith("  - Any failure of the opener or of a chunk read, ")]
    assert len(at) == 1 and at[0].count(
        "raises the `ProviderError` v1.878 raises for it (a body cut short of its length from v1.882 on, and a chunked "
        "one cut short with the counts http.client writes for its own read, 6 v1.882), and a body read in time") == 1


def test_the_changelog_holds_v1_882_before_v1_883_and_its_clause_left_the_status_line():
    # named ..._and_its_clause_ends_the_status_line until v1.887 (row T130), whose clause pushed v1.882's off
    # named ..._and_its_clause_comes_second until v1.886 (row DOC78), whose clause pushed v1.881's off
    # named test_the_changelog_ends_with_v1_882_and_the_status_line_leads_with_it until v1.883 (row T129), whose
    # line ends the file and whose clause leads
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-309].startswith("- v1.882 (2026-12-09): spec, code and tests (6, row T128, review iter-793 "
                                    "should-fix 1). With a time left, `OpenAICompatibleProvider.complete` raises "
                                    "v1.878's `IncompleteRead` failure for a body cut short of its `Content-Length`")
    assert "a chunked body cut short is stated: its counts may differ, and a cut at a size line that reads as 0 " \
        "raises on neither path" in changelog[-309]
    assert changelog[-309].endswith("without a time left nothing changes.")
    assert changelog[-310].startswith("- v1.881 (2026-12-09): ")
    assert changelog[-308].startswith("- v1.883 (2026-12-09): ")
    assert len(changelog[-309].encode("utf-8")) <= 600 and changelog[-309].isascii()
    status = (ROOT / "DESIGN.md").read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1190, 2027-01-01 (v1.1190, ")  # the newest version leads (each version moves this pin)
    assert "; v1.882, " not in status and "(row T128)" not in status  # from v1.887 (row T130)
    assert "; v1.881, " not in status and "(row REDACT2)" not in status  # from v1.886 (row DOC78)
    assert status.endswith("provider completion's counts are (row PAIRTOK1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and "(row DEADLINE1b2)" not in status and status.isascii()
