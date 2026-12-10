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
import json
import math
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


def test_one_chunk_read_of_three_socket_reads_holds_the_call_past_its_time_left():
    clock = Clock()
    # 1 s per socket read: the head ends at 1.0, the chunk reads at 3.0, 4.0 and 7.0; 4.5 s is passed in the third,
    # which made three socket reads, so the call stops 2.5 s past its time left with both chunks read
    assert outcome(provider_over(PIECES, clock, 1.0), time_left_s=4.5) == ran_out(4.5, len(BODY))
    assert clock.now == 7.0 and clock.reads == 5


@pytest.mark.parametrize("left, read, now", [(2.5, 10, 3.0), (3.5, 30, 4.0)])
def test_a_time_left_passed_in_a_one_read_chunk_read_stops_one_socket_read_past_it(left, read, now):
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


@pytest.mark.parametrize("head", [LENGTH_HEAD, CLOSE_HEAD])
def test_a_body_not_sent_chunked_makes_at_most_one_socket_read_per_chunk_read(head):
    response, stream = response_over([head] + [BODY[i:i + 20] for i in range(0, len(BODY), 20)])
    calls = reads_of(response, stream)
    assert b"".join(got for got, _ in calls) == BODY
    assert all(reads <= 1 for _, reads in calls)
    assert [reads for _, reads in calls][:-1] == [1] * 6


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


@pytest.mark.parametrize("read", [1, 2, 3])
def test_a_clock_that_raises_gives_the_provider_error_of_any_failure(read):
    provider = OpenAICompatibleProvider(BASE, opener=lambda request, timeout: Whole(),
                                        clock=failing_at(read, RuntimeError("the clock stopped")))
    assert outcome(provider, time_left_s=5.0) == (f"request to {URL} failed: RuntimeError: the clock stopped",
                                                  None, None)


@pytest.mark.parametrize("read, order", [(1, "'float' and 'NoneType'"), (2, "'NoneType' and 'float'"),
                                         (3, "'NoneType' and 'float'")])
def test_a_clock_that_returns_none_gives_a_type_error_provider_error(read, order):
    provider = OpenAICompatibleProvider(BASE, opener=lambda request, timeout: Whole(), clock=failing_at(read, None))
    assert outcome(provider, time_left_s=5.0) == (
        f"request to {URL} failed: TypeError: unsupported operand type(s) for -: {order}", None, None)


def test_a_timeout_of_none_with_a_time_left_gives_a_type_error_provider_error():
    provider = OpenAICompatibleProvider(BASE, opener=lambda request, timeout: Whole(), clock=lambda: 0.0)
    message, status, retry_after = outcome(provider, timeout_s=None, time_left_s=5.0)
    assert message.startswith(f"request to {URL} failed: TypeError: ") and status is None and retry_after is None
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


# the spec

def design_six():
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    return design, design[design.index("## 6. Providers"):design.index("## 7. ")].rstrip("\n").split("\n")


def test_design_6_ends_with_v1_883():
    design, six = design_six()
    assert six[-2].startswith("- v1.883 what one chunk read may wait for (row T129, review iter-793 should-fix 2, "
                              "nits 1 and 4): 6 v1.879 bounds how far a body that keeps arriving may hold the call")
    assert six[-1].startswith("  - Tests (tests/test_provider_chunked_reads.py): ")
    assert six[-3].startswith("  - Tests (tests/test_provider_short_body.py): ")
    bullet = "\n".join(six[-2:])
    assert bullet.isascii() and not any(d in bullet for d in NO_DASH)
    for words in ("which holds as worded for an `http.client.HTTPResponse` not sent chunked",
                  "changes no code, so every result, read, clock read and message is v1.882's",
                  "whose `_get_chunk_left` first reads the CRLF that closes the previous chunk, then the next size "
                  "line (one `readline` of up to 65,537 bytes",
                  "every trailer line up to the blank one, before its one read of chunk data",
                  "so one chunk read may make several reads of its socket, each taking up to that `timeout`, their "
                  "number bounded by nothing the adapter sets",
                  "the adapter reads its clock after no empty chunk, so a body whose last chunk or trailers arrive "
                  "past the time left still gives its completion, late",
                  "the name lookup (`socket.getaddrinfo`, which takes no timeout) not at all",
                  "an opener that runs past the time left is stopped only then, `after 0 body bytes`, with no body read",
                  "so a body under 65,536 bytes is read by one read and the time left is checked only once all of it "
                  "has arrived",
                  "a clock that raises, or that returns a value its subtraction or comparison refuses (None, say), "
                  "and a `timeout_s` of None with a time left raise `request to <url> failed: <name>: <detail>`",
                  "as the executor does (7), takes as the model's failure",
                  "The reads stay inside the `try`, not moved above it",
                  "A clock that returns nan never compares as reached"):
        assert bullet.count(words) == 1, words
    assert all(len(line.encode("utf-8")) <= 6_000 for line in six[-2:])
    # v1.879's bullet points here, so its bound reads true as written
    at = [line for line in design.split("\n") if line.startswith("- v1.879 time left (row DEADLINE1c, ")]
    assert len(at) == 1
    assert at[0].count("(for a body not sent chunked, with a length or read to the close, an "
                       "`http.client.HTTPResponse` makes at most one read of its socket in it, 6 v1.883)") == 1
    assert at[0].endswith("whose blocking socket operations each take at most that `timeout` (for a body not sent "
                          "chunked; 6 v1.883 states a chunked one, the opener's own time, a response with `read` "
                          "alone and a failing clock)")


def test_the_changelog_ends_with_v1_883_and_the_status_line_leads_with_it():
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-1].startswith("- v1.883 (2026-12-09): spec and tests (6, row T129, review iter-793 should-fix "
                                    "2, nits 1 and 4). v1.879's bound on how far a body read may run past its time "
                                    "left is stated for the cases it left out")
    assert changelog[-1].endswith("a failing clock gives v1.878's `ProviderError`, and no code changes.")
    assert changelog[-2].startswith("- v1.882 (2026-12-09): ")
    assert len(changelog[-1].encode("utf-8")) <= 600 and changelog[-1].isascii()
    status = (ROOT / "DESIGN.md").read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.883, 2026-12-09 (v1.883, spec and tests: one chunk read of a chunked body, "
                             "the opener's own time, a response with `read` alone and a failing clock are stated "
                             "beside the length case (row T129); v1.882, spec, code and tests: ")
    assert status.endswith("and raises `ProviderError` (row DEADLINE1c1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and "(row DEADLINE1b2)" not in status and status.isascii()
