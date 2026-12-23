"""DESIGN 6 v1.883 (row T129, review iter-793 should-fix 2, nits 1 and 4): what one chunk read may wait for.

v1.879 bounds how far a body that keeps arriving may hold the call past its time left by one chunk read whose blocking
socket operations each take at most the opener's `timeout`. That holds as worded for an `http.client.HTTPResponse` not
sent chunked. A chunked one reads the closing CRLF, the next size line and, at the last chunk, every trailer line before
its one read of chunk data, so one chunk read may make several socket reads, and trailers that arrive past the time left
still give the completion. The opener's own time is checked only once it returns, a response with `read` alone reads a
body under 65,536 bytes at once, and a failing clock gives v1.878's `ProviderError`. No code changes; these tests pin it.
"""

import http.client
import io
import inspect
import json
import math
import socket
from pathlib import Path

import pytest
from model_routing import OpenAICompatibleProvider, ProviderError
from model_routing.providers import BODY_CHUNK_BYTES

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://example.org/v1"
URL = "https://example.org/v1/chat/completions"
MESSAGES = [{"role": "user", "content": "Judge this fictional answer."}]
BODY = json.dumps({"choices": [{"message": {"content": "fine"}}],
                   "usage": {"prompt_tokens": 3, "completion_tokens": 2}}).encode("utf-8")
FIRST, SECOND = BODY[:30], BODY[30:]
CHUNKED_HEAD = b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nTransfer-Encoding: chunked\r\n\r\n"
LENGTH_HEAD = (b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: "
               + str(len(BODY)).encode("ascii") + b"\r\n\r\n")
CLOSE_HEAD = b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nConnection: close\r\n\r\n"
NO_DASH = ("\u2013", "\u2014")


def size_line(data):
    return f"{len(data):x}\r\n".encode("ascii")


# each piece arrives on its own socket read: the first chunk's data in two pieces, then the second chunk, then the
# last chunk's size line, one trailer line and the blank line that ends the trailers
PIECES = [CHUNKED_HEAD, size_line(FIRST), FIRST[:10], FIRST[10:], b"\r\n", size_line(SECOND), SECOND, b"\r\n",
          b"0\r\n", b"X-Note: a\r\n", b"\r\n"]


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("tests inject an opener, never the network")
    monkeypatch.setattr("urllib.request.urlopen", forbidden)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)


class Clock:
    """A fake clock: ``now`` moves only when a stream or an opener moves it; ``reads`` counts the calls."""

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


def response_over(pieces, clock=None, step=0.0):
    """A real ``http.client.HTTPResponse`` past its head, and the stream under it."""
    stream = Trickle(pieces, clock, step)
    response = http.client.HTTPResponse(Socket(stream))
    response.begin()
    return response, stream


def reads_of(response, stream):
    """Each ``read1`` result until the empty one, with the socket reads that call made."""
    calls = []
    while True:
        before = stream.reads
        got = response.read1(BODY_CHUNK_BYTES)
        calls.append((got, stream.reads - before))
        if not got:
            return calls


def provider_over(pieces, clock, step):
    def opener(request, timeout):
        return response_over(pieces, clock, step)[0]
    return OpenAICompatibleProvider(BASE, opener=opener, clock=clock)


def outcome(provider, timeout_s=30, **kwargs):
    """The completion's text, or the ``ProviderError``'s message, status and retry time."""
    try:
        return provider.complete("fiction/a", MESSAGES, timeout_s, **kwargs).text
    except ProviderError as error:
        return str(error), error.status, error.retry_after


def ran_out(left, read):
    return f"request to {URL} ran out of its time left of {left!r} s after {read} body bytes", None, None


# a chunked body: one chunk read may make several socket reads

def test_a_chunked_body_comes_back_as_it_arrives_and_b_empty_at_the_last_chunk():
    response, stream = response_over(PIECES)
    assert stream.reads == 1  # the head
    # the first chunk's size line and its first piece; its second piece; the CRLF closing it, the second size line
    # and the second chunk; the CRLF closing that, the last size line, the trailer line and the blank line
    assert reads_of(response, stream) == [(FIRST[:10], 2), (FIRST[10:], 1), (SECOND, 3), (b"", 4)]
    assert stream.pieces == [] and response.isclosed()


def test_a_size_line_that_arrives_in_pieces_is_read_in_as_many_socket_reads():
    # review iter-797 nit 8: the first size line, `1e`, arrives in three pieces before the first chunk's data
    pieces = [CHUNKED_HEAD, b"1", b"e\r", b"\n", FIRST, b"\r\n", size_line(SECOND), SECOND, b"\r\n", b"0\r\n\r\n"]
    response, stream = response_over(pieces)
    assert reads_of(response, stream) == [(FIRST, 4), (SECOND, 3), (b"", 2)]


def test_one_chunk_read_of_three_socket_reads_holds_the_call_past_its_time_left():
    clock = Clock()
    # 1 s per socket read: the head ends at 1.0, the chunk reads at 3.0, 4.0 and 7.0; 4.5 s is passed in the third,
    # which made three socket reads, so the call stops 2.5 s past its time left with both chunks read
    assert outcome(provider_over(PIECES, clock, 1.0), time_left_s=4.5) == ran_out(4.5, len(BODY))
    assert clock.now == 7.0 and clock.reads == 5


@pytest.mark.parametrize("left, read, now", [(2.5, 10, 3.0), (3.5, 30, 4.0)])
def test_a_time_left_passed_in_an_early_chunk_read_stops_at_that_read_s_end(left, read, now):
    # the first chunk read makes two socket reads (its size line at 2.0, its data at 3.0), the second one (4.0)
    clock = Clock()
    assert outcome(provider_over(PIECES, clock, 1.0), time_left_s=left) == ran_out(left, read)
    assert clock.now == now


def test_the_last_chunk_and_its_trailers_arriving_past_the_time_left_still_give_the_completion():
    clock = Clock()
    # both chunks read by 7.0 at a time left of 7.5; the read that meets the last chunk makes four socket reads,
    # to 11.0, and returns b"", after which no clock is read
    assert outcome(provider_over(PIECES, clock, 1.0), time_left_s=7.5) == "fine"
    assert clock.now == 11.0 and clock.reads == 5


def test_trailers_that_arrive_past_the_time_left_give_the_completion_late():
    pieces = [CHUNKED_HEAD, size_line(BODY) + BODY + b"\r\n", b"0\r\n"] \
        + [f"X-Note-{i}: a\r\n".encode("ascii") for i in range(5)] + [b"\r\n"]
    clock = Clock()
    # the head at 1.0, the whole chunk at 2.0, then the last size line and six trailer reads: 9.0 for a time left of 3.5
    assert outcome(provider_over(pieces, clock, 1.0), time_left_s=3.5) == "fine"
    assert clock.now == 9.0 and clock.reads == 3


@pytest.mark.parametrize("head, last", [(LENGTH_HEAD, 0), (CLOSE_HEAD, 1)])
def test_a_body_not_sent_chunked_makes_at_most_one_socket_read_per_chunk_read(head, last):
    response, stream = response_over([head] + [BODY[i:i + 20] for i in range(0, len(BODY), 20)])
    calls = reads_of(response, stream)
    assert b"".join(got for got, _ in calls) == BODY
    # one per piece; at the end none once the length is read, one to meet the close (review iter-797 nit 7)
    assert [reads for _, reads in calls] == [1] * 6 + [last]


def test_a_close_that_arrives_past_the_time_left_gives_the_completion_late():
    # review iter-797 nit 5: the body is read at 2.0, within 2.5; the read that meets the close ends at 3.0 and
    # returns b"", after which no clock is read
    clock = Clock()
    assert outcome(provider_over([CLOSE_HEAD, BODY], clock, 1.0), time_left_s=2.5) == "fine"
    assert clock.now == 3.0 and clock.reads == 3


# the opener's own time

def test_an_opener_that_runs_past_the_time_left_is_stopped_once_it_returns_with_no_body_read():
    clock, seen = Clock(), []

    class Response:
        def read1(self, n):
            seen.append("read1")
            return BODY

        def close(self):
            seen.append("close")

    def opener(request, timeout):
        seen.append(timeout)
        clock.now += 10.0  # a slow lookup, connect or head: nothing reads the clock while the opener runs
        return Response()

    provider = OpenAICompatibleProvider(BASE, opener=opener, clock=clock)
    assert outcome(provider, time_left_s=2.0) == ran_out(2.0, 0)
    assert seen == [2.0, "close"] and clock.reads == 2


# a response with read alone

class ReadAlone:
    """A response with ``read`` alone, over a buffered file, whose ``read(n)`` waits for n bytes or the end."""

    def __init__(self, stream):
        self.file, self.asked = io.BufferedReader(stream), []

    def read(self, n=-1):
        self.asked.append(n)
        return self.file.read(n)

    def close(self):
        pass


def test_a_response_with_read_alone_reads_a_body_under_65536_bytes_by_one_read():
    clock = Clock()
    stream = Trickle([BODY[i:i + 20] for i in range(0, len(BODY), 20)], clock, 1.0)
    response = ReadAlone(stream)
    provider = OpenAICompatibleProvider(BASE, opener=lambda request, timeout: response, clock=clock)
    # six pieces and the end in one read: the time left of 2.5 s is checked only at 7.0, with the whole body read
    assert outcome(provider, time_left_s=2.5) == ran_out(2.5, len(BODY))
    assert response.asked == [BODY_CHUNK_BYTES] and stream.reads == 7 and clock.reads == 3


# a failing clock

class Whole:
    def __init__(self):
        self.reads = 0

    def read1(self, n):
        self.reads += 1
        return BODY if self.reads == 1 else b""

    def close(self):
        pass


def failing_at(read, value):
    """A clock that returns 0.0 but at its ``read``-th call, where it raises or returns ``value``."""
    count = [0]

    def clock():
        count[0] += 1
        if count[0] == read:
            if isinstance(value, Exception):
                raise value
            return value
        return 0.0
    return clock


class Opener:
    """An opener that counts its calls and gives a ``Whole`` response."""

    def __init__(self):
        self.calls = 0

    def __call__(self, request, timeout):
        self.calls += 1
        return Whole()


@pytest.mark.parametrize("read", [1, 2, 3])
def test_a_clock_that_raises_gives_the_provider_error_of_any_failure(read):
    opener = Opener()
    provider = OpenAICompatibleProvider(BASE, opener=opener, clock=failing_at(read, RuntimeError("the clock stopped")))
    assert outcome(provider, time_left_s=5.0) == (f"request to {URL} failed: RuntimeError: the clock stopped",
                                                  None, None)
    assert opener.calls == (0 if read == 1 else 1)  # a raise at the first read comes before the opener


def test_a_clock_that_raises_a_provider_error_takes_v1_878_s_provider_error_branch():
    # review iter-797 nit 2: as an opener's ProviderError does, it keeps its own message and status
    opener = Opener()
    provider = OpenAICompatibleProvider(BASE, opener=opener,
                                        clock=failing_at(1, ProviderError("the clock stopped", status=503)))
    assert outcome(provider, time_left_s=5.0) == ("the clock stopped", 503, None) and opener.calls == 0


def test_a_clock_that_returns_a_complex_gives_a_type_error_from_the_comparison():
    provider = OpenAICompatibleProvider(BASE, opener=Opener(), clock=failing_at(2, 1j))
    assert outcome(provider, time_left_s=5.0) == (
        f"request to {URL} failed: TypeError: '>=' not supported between instances of 'complex' and 'float'", None, None)


@pytest.mark.parametrize("read, order", [(1, "'float' and 'NoneType'"), (2, "'NoneType' and 'float'"),
                                         (3, "'NoneType' and 'float'")])
def test_a_clock_that_returns_none_gives_a_type_error_provider_error(read, order):
    opener = Opener()
    provider = OpenAICompatibleProvider(BASE, opener=opener, clock=failing_at(read, None))
    assert outcome(provider, time_left_s=5.0) == (
        f"request to {URL} failed: TypeError: unsupported operand type(s) for -: {order}", None, None)
    assert opener.calls == 1  # a None at the first read is met only at the next, once the opener has returned


def test_a_timeout_of_none_with_a_time_left_gives_a_type_error_provider_error():
    opener = Opener()
    provider = OpenAICompatibleProvider(BASE, opener=opener, clock=lambda: 0.0)
    assert outcome(provider, timeout_s=None, time_left_s=5.0) == (
        f"request to {URL} failed: TypeError: '<' not supported between instances of 'float' and 'NoneType'", None, None)
    assert opener.calls == 0
    # without a time left v1.878 passes it as is
    seen = []
    plain = OpenAICompatibleProvider(BASE, opener=lambda request, timeout: seen.append(timeout) or Unread())
    assert outcome(plain, timeout_s=None) == "fine" and seen == [None]


class Unread:
    def read(self, n=-1):
        return BODY

    def close(self):
        pass


def test_a_clock_that_returns_nan_never_reaches_the_time_left():
    clock = Clock()
    clock.now = math.nan
    stream_clock = Clock()
    provider = OpenAICompatibleProvider(BASE, opener=lambda request, timeout: response_over(PIECES, stream_clock,
                                                                                            1.0)[0], clock=clock)
    assert outcome(provider, time_left_s=0.5) == "fine"
    assert clock.reads == 5 and stream_clock.now == 11.0


class Parts:
    def __init__(self, parts):
        self.parts = list(parts)

    def read1(self, n):
        return self.parts.pop(0) if self.parts else b""

    def close(self):
        pass


@pytest.mark.parametrize("times, expected", [
    ([math.nan, 100.0, 100.0, 100.0], "fine"),  # nan at the first read alone: every difference is nan
    ([0.0, math.nan, 100.0, 100.0], ran_out(5.0, 50)),  # nan once the opener returns: only that check skipped
])
def test_a_nan_at_one_read_skips_its_checks_as_stated(times, expected):
    # review iter-797 nit 4
    times = iter(times)
    provider = OpenAICompatibleProvider(BASE, opener=lambda request, timeout: Parts([BODY[:50], BODY[50:]]),
                                        clock=lambda: next(times))
    assert outcome(provider, time_left_s=5.0) == expected


def test_the_line_limit_and_the_lookup_the_bullet_names():
    # review iter-797 nit 8: one `readline` of up to 65,537 bytes; the name lookup takes no timeout
    assert http.client._MAXLINE == 65_536
    assert list(inspect.signature(socket.getaddrinfo).parameters) == ["host", "port", "family", "type", "proto",
                                                                       "flags"]


# the spec

def design_six():
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    return design, design[design.index("## 6. Providers"):design.index("## 7. ")].rstrip("\n").split("\n")


def test_design_6_states_v1_883_before_v1_889():
    # named test_design_6_ends_with_v1_883 until v1.889 (row DOC79), whose bullet ends DESIGN 6, so each line
    # here is one further from the end
    design, six = design_six()
    # one further from the end of 6 from v1.937 (row REC5), whose item ends it
    assert six[-4].startswith("- v1.883 what one chunk read may wait for (row T129, review iter-793 should-fix 2, "
                              "nits 1 and 4): 6 v1.879 bounds how far a body that keeps arriving may hold the call")
    assert six[-3].startswith("  - Tests (tests/test_provider_chunked_reads.py): ")
    assert six[-2].startswith("- v1.889 README redaction (row DOC79; ")
    assert six[-5].startswith("  - Tests (tests/test_provider_short_body.py): ")
    bullet = "\n".join(six[-4:-2])
    assert bullet.isascii() and not any(d in bullet for d in NO_DASH)
    for words in ("which holds as worded for an `http.client.HTTPResponse` not sent chunked",
                  "changes no code, so every result, read, clock read and message is v1.882's",
                  "which, once the previous chunk's data is all read, has `_get_chunk_left` read the CRLF that closes "
                  "that chunk and then the next size line (one `readline` of up to 65,537 bytes",
                  "in as many reads as its pieces take), and then makes its one read of chunk data",
                  "every trailer line up to the blank one or the close and returns `b\"\"` with no read of chunk data",
                  "So one chunk read may make several reads of its socket, each taking up to that `timeout`, their "
                  "number bounded by nothing the adapter sets",
                  "so a body whose every chunk of data was read within the time left, but whose `0` size line or "
                  "trailers arrive past it, still gives its completion, late (review iter-797 should-fix 1)",
                  "so does a body read to the close whose close arrives past the time left, after one socket read",
                  "(a connect to each address the name lookup returns, in order, until one connects)",
                  "the name lookup (`socket.getaddrinfo`, which takes no timeout) not at all",
                  "an opener that runs past the time left is stopped only then, `after 0 body bytes`, with no body read",
                  "so a body under 65,536 bytes is read by one read and the time left is checked only once all of it "
                  "has arrived",
                  "a clock that raises, or that returns a value its subtraction or comparison refuses (None or a "
                  "complex, say), and a `timeout_s` of None with a time left raise what the same failure of the "
                  "opener raises", "but an `urllib.error.HTTPError` or a `ProviderError`, which take their own "
                  "v1.878 branches, `request to <url> failed: <name>: <detail>`",
                  "The opener is not called when the first clock read raises or `timeout_s` is None",
                  "as the executor does (7), takes as the model's failure",
                  "The reads stay inside the `try`, not moved above it",
                  "A clock that returns nan at its first read, or at every read, never compares as reached",
                  "a nan at a later read alone skips only that read's check (nit 4)"):
        assert bullet.count(words) == 1, words
    assert all(len(line.encode("utf-8")) <= 6_000 for line in six[-4:-2])
    # v1.879's bullet points here, so its bound reads true as written
    at = [line for line in design.split("\n") if line.startswith("- v1.879 time left (row DEADLINE1c, ")]
    assert len(at) == 1
    assert at[0].count("(for a body not sent chunked, with a length or read to the close, an "
                       "`http.client.HTTPResponse` makes at most one read of its socket in it, 6 v1.883)") == 1
    assert at[0].endswith("whose blocking socket operations each take at most that `timeout` (for a body not sent "
                          "chunked; 6 v1.883 states a chunked one, the opener's own time, a response with `read` "
                          "alone and a failing clock)")


def test_the_changelog_holds_v1_883_before_v1_884_and_its_clause_left_the_status_line():
    # named ..._and_its_clause_ends_the_status_line until v1.888 (row T131), whose clause pushed v1.883's off
    # named ..._and_its_clause_comes_second until v1.887 (row T130), whose clause pushed v1.882's off
    # named test_the_changelog_ends_with_v1_883_and_the_status_line_leads_with_it until v1.884 (row DEADLINE1c2),
    # whose line follows it and whose clause leads the Status line
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-202].startswith("- v1.883 (2026-12-09): spec and tests (6, row T129, review iter-793 should-fix "
                                    "2, nits 1 and 4). v1.879's bound on how far a body read may run past its time "
                                    "left is stated for the cases it left out")
    assert changelog[-202].endswith("a failing clock gives v1.878's `ProviderError`, and no code changes.")
    assert changelog[-203].startswith("- v1.882 (2026-12-09): ")
    assert len(changelog[-202].encode("utf-8")) <= 600 and changelog[-202].isascii()
    status = (ROOT / "DESIGN.md").read_text(encoding="utf-8").split("\n")[2]
    assert changelog[-201].startswith("- v1.884 (2026-12-09): ")
    assert status.startswith("Status: v1.1084, 2026-12-22 (v1.1084, ")  # the newest version leads (each version moves this pin)
    assert "; v1.883, " not in status and "(row T129)" not in status  # from v1.888 (row T131)
    assert status.endswith("end with `OpenAICompatibleProvider`'s `TypeError` (row MSG1b); earlier versions are in CHANGELOG.md)")
    assert "; v1.882, " not in status and "(row T128)" not in status  # from v1.887 (row T130)
    assert status.count("; v1.") == 4 and "(row DEADLINE1b2)" not in status and status.isascii()
