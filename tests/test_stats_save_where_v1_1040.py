"""DESIGN 4.3 v1.1040 (row STATS1d, review iter-997 nits 2 and 4): where two clauses of v1.1004's items, in
v1.1033's words, hold, with no code change.

v1.1004 record says `os.open` runs a signal handler only at an `EINTR` before it makes the file, and so `made` holds
the descriptor from the instant the file is made; that holds on a local file system, while on a network one an
interrupted create may already have made the file, and an `os.open` that then raises leaves `made` empty and the
file in the folder for the next `calibrate` run that holds the stats file's lock. v1.1004 unchanged's clause that a
second stop before the `except`'s `os.close` leaves the descriptor open holds when the first stop came before the
save hands the descriptor to `os.close`. The behaviour tests pin each case on the code as it stands, so they pass
at v1.1039's code too; the spec tests fail there.
"""

import errno
import hashlib
import inspect
import os
import re
import sys
from pathlib import Path

import pytest

import model_routing.cli as cli
import model_routing.stats as stats_module
from model_routing.stats import Stats

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
END = "; earlier versions are in CHANGELOG.md)"
TEMP = re.compile(r"\.stats-[0-9a-f]{16}-[0-9a-f]{16}\.tmp")  # v1.1031's form (row STATS2)
CODE = stats_module._save_whole.__code__
SOURCE, FIRST = inspect.getsourcelines(stats_module._save_whole)
NEW_FLAGS = os.O_CREAT | os.O_EXCL   # only the new file is opened with both


def line_of(text):
    [n] = [FIRST + i for i, x in enumerate(SOURCE) if x.strip() == text]
    return n


class Cut(BaseException):
    """A stop such as a signal handler raises: no ``except Exception`` catches it."""


def rich():
    s = Stats()
    s.add("t", "v/a", 9, 10, input_tokens=1200, output_tokens=300, token_trials=10)
    s.add("t", "v/b", 4, 5)
    return s


def old_file(folder):
    """A stats file of one row in ``folder`` and its bytes."""
    path = folder / "stats.json"
    small = Stats()
    small.add("t", "v/a", 1, 2)
    small.save(path)
    return path, path.read_bytes()


def temps(folder):
    return sorted(name for name in os.listdir(folder) if TEMP.fullmatch(name))


def is_open(fd):
    try:
        os.fstat(fd)
    except OSError as exc:
        assert exc.errno == errno.EBADF, exc
        return False
    return True


def traced(stop, fn):
    """``fn()`` with ``stop(frame)`` called at each line event of ``_save_whole``; a trace that raises is unset by
    Python, so ``stop`` raises at most once, and the trace is put back after."""
    def local(frame, event, arg):
        if event == "line":
            stop(frame)
        return local

    def calls(frame, event, arg):
        return local if event == "call" and frame.f_code is CODE else None
    before = sys.gettrace()
    sys.settrace(calls)
    try:
        fn()
    finally:
        sys.settrace(before)


@pytest.mark.parametrize("then", ["a stop from the handler", "the retry finding the name taken"])
def test_an_os_open_that_makes_the_file_and_then_raises_leaves_it_for_the_next_locked_run(tmp_path, monkeypatch,
                                                                                          then):
    # as an interrupted create on a network file system may: the server made the file, the call raised (nit 2)
    path, before = old_file(tmp_path)
    real, made = os.open, []

    def interrupted(name, flags, mode=0o777):
        if flags & NEW_FLAGS != NEW_FLAGS:
            return real(name, flags, mode)
        os.close(real(name, flags, mode))
        made.append(name)
        if then == "a stop from the handler":
            raise Cut("as os.open retries at EINTR")
        return real(name, flags, mode)   # the retry: O_EXCL finds the name taken
    with monkeypatch.context() as m:
        m.setattr(os, "open", interrupted)
        with pytest.raises(BaseException) as info:
            rich().save(path)
    if then == "a stop from the handler":
        assert type(info.value) is Cut
    else:   # v1.1000 failure: raised again naming the path as given
        assert type(info.value) is FileExistsError and info.value.errno == errno.EEXIST
        assert info.value.filename == str(path)
    [name] = made
    [left] = temps(tmp_path)
    assert os.path.basename(name) == left and left.startswith(".stats-" + stats_module._temp_tie("stats.json") + "-")
    assert sorted(os.listdir(tmp_path)) == sorted(["stats.json", left]) and path.read_bytes() == before
    assert (tmp_path / left).read_bytes() == b""
    cli._drop_leftovers(str(path) + ".lock")   # what the next calibrate run that holds the lock runs (10 v1.1031)
    assert os.listdir(tmp_path) == ["stats.json"] and path.read_bytes() == before


@pytest.mark.parametrize("first", ["os.replace", "os.close"])
def test_a_first_stop_past_the_hand_over_leaves_the_except_no_close(tmp_path, monkeypatch, first):
    # nit 4: after a first stop past the hand-over the except closes nothing, so a second stop has no close to
    # come before; the descriptor is closed by the save's own close, or left open by a stop inside that close
    path, before = old_file(tmp_path)
    close_line, unlink_line = line_of("os.close(made[0])"), line_of("os.unlink(new)")
    real_close, seen, held = os.close, [], []

    def stop(frame):
        seen.append(frame.f_lineno)
        if frame.f_lineno == unlink_line and not held:
            held.append((list(frame.f_locals["made"]), frame.f_locals["handed"]))
            raise Cut("second")

    def replace(src, dst, **kw):
        raise Cut("first")

    def close(fd):
        names = temps(tmp_path)
        if names and os.fstat(fd).st_ino == os.stat(tmp_path / names[0]).st_ino:
            raise Cut("first")   # handed to os.close, the close not yet done
        real_close(fd)
    with monkeypatch.context() as m:
        if first == "os.replace":
            m.setattr(os, "replace", replace)
        else:
            m.setattr(os, "close", close)
        with pytest.raises(Cut) as info:
            traced(stop, lambda: rich().save(path))
    assert info.value.args == ("second",) and info.value.__context__.args == ("first",)
    [([fd], handed)] = held
    assert handed is True and line_of("if made and not handed:") in seen and close_line not in seen
    [left] = temps(tmp_path)
    try:
        assert sorted(os.listdir(tmp_path)) == sorted(["stats.json", left]) and path.read_bytes() == before
        if first == "os.replace":
            assert not is_open(fd)   # closed by the save's own os.close
        else:
            assert os.fstat(fd).st_ino == os.stat(tmp_path / left).st_ino   # left open
    finally:
        if first == "os.close":
            real_close(fd)
        os.unlink(tmp_path / left)


def test_the_save_sets_handed_just_before_it_hands_the_descriptor_to_os_close():
    body = [x.split("#")[0].strip() for x in SOURCE]
    at = body.index("handed = True")
    assert body[at + 1] == "os.close(fd)" and body.count("handed = True") == 1
    check = body.index("if made and not handed:")
    assert body[check + 1:check + 3] == ["try:", "os.close(made[0])"]


# --- the spec, CHANGELOG and Status lines -----------------------------------------------------------------------

WORDS = (
    "  - v1.1040 words (row STATS1d, review iter-997 nits 2 and 4; 4.3 v1.1004, v1.1033): two clauses of "
    "v1.1004's items, in v1.1033's words, hold under a condition neither version states. v1.1004 record's "
    "parenthesis, that `os.open` runs a signal handler only when its system call is interrupted, `EINTR`, "
    "before it makes the file, and with it v1.1033 words' `os.open` past its `EINTR` retry among the calls "
    "it names and v1.1004 record's next sentence, that from the instant the file is made `made` holds its "
    "descriptor, hold on a local file system. On a network file system the call may be interrupted after the "
    "server has made the file, so an `os.open` that then raises, by a stop from the handler, say, or by its "
    "retry finding the name taken (`FileExistsError`, by `O_EXCL`), leaves `made` empty and the new file in "
    "the folder, where only the next `calibrate` run into that stats file that holds its lock removes it "
    "(4.3 v1.1031 limits, 10 v1.1031). And v1.1004 unchanged's clause that the descriptor is left open too "
    "when the second stop comes before the `except`'s `os.close` holds when the first stop came before the "
    "save sets `handed` to True, just before it hands the descriptor to `os.close`, since only then does the "
    "`except` close it: after a first stop past that point a second stop has no close to come before, and "
    "the descriptor is closed by the save's own `os.close`, or, after a first stop in the instant after the "
    "hand-over and before that close is done, left open, as v1.1004 unchanged's next sentence says.")
UNCHANGED = (
    "  - v1.1040 unchanged: v1.1004's and v1.1033's items keep their bytes, the words each version gave; "
    "every function, check, message, exit code and output, so `_save_whole` and every save and stop v1.1004 "
    "and v1.1033 state, every README transcript and evidence file; `model_routing.__all__`.")
TESTS = (
    "  - v1.1040 tests (tests/test_stats_save_where_v1_1040.py): a save whose `os.open` of the new file "
    "makes it and then raises, by a stop or by a retry's `FileExistsError` naming the path, leaving the old "
    "file's bytes and that file, empty and named with the stats file's T, which `_drop_leftovers` then "
    "removes; a first stop past the hand-over, raised by `os.replace` or by `os.close` before it closes the "
    "descriptor, and a second at the `except`'s `os.unlink`, leaving the new file with no line event at the "
    "`except`'s `os.close`, the descriptor closed after `os.replace` and open after `os.close`; this item's "
    "two conditions, v1.1004's and v1.1033's items by their sha256 digests, these items' place after "
    "v1.1033's and before v1.1006's, and the CHANGELOG and Status lines. "
    "tests/test_stats_save_words_v1_1033.py finds these items after its own and "
    "tests/test_calibrate_changed_v1_1006.py its own after these.")
ITEMS = [WORDS, UNCHANGED, TESTS]
CONDITIONS = [   # each condition's words, once in WORDS
    "hold on a local file system. On a network file system the call may be interrupted after the server has "
    "made the file",
    "holds when the first stop came before the save sets `handed` to True, just before it hands the "
    "descriptor to `os.close`, since only then does the `except` close it",
]
KEPT = [   # each v1.1004 and v1.1033 item of 4.3 by its start and the sha256 of its bytes at v1.1039
    ("  - v1.1004 stop ", "51bfcd2c7d1e5b8fa50fe93570f1d07d94ae74b9d2d1c678e0b7688b1a77711b"),
    ("  - v1.1004 record: ", "1fab2e8d3b17a47a2841bd40934513bda9d4a58859a5981399d77b75211b6001"),
    ("  - v1.1004 not chosen: ", "79a25c6c0f7d7a96204428aefcccd4c5b4f28fdc8ba71585ef0ac2dfe7575e4d"),
    ("  - v1.1004 unchanged: ", "1c6ad33a90298ab60ff6b9f0421fdd784ba62c6bdd9ba38ba8908eb853746898"),
    ("  - v1.1004 code: ", "b9119ba1c65939d2a84b70deb7ef4b7b1cb130077ed50ba8a8d26e728b087e35"),
    ("  - v1.1004 tests ", "ed5ba95c59de16b60593855ea5f0bf3deb94b92d98b1e45082d79b4aabf86eda"),
    ("  - v1.1033 words ", "44306979debc6c149858da2a01be139936cd51d26a57bc15a1af522608f30b75"),
    ("  - v1.1033 restated in place: ", "85552b7fb25c594b80423ff24db5871b8749ec8da5c0e2aac273c85325cf3a9b"),
    ("  - v1.1033 unchanged: ", "10ed222e5bdc90c210be891a0f069826ab67486cbc30ee44759712ebc500be30"),
    ("  - v1.1033 tests ", "9a16a701ace09a76fecc67aacc8322a81f97b57082450317df892ce69dddf281"),
]
LINE = (
    "- v1.1040 (2026-12-19): docs and tests (4.3, row STATS1d, review iter-997 nits 2 and 4). DESIGN 4.3 "
    "says that v1.1004 record's clause that an `os.open` interrupted by `EINTR` has made no file holds on a "
    "local file system, a network one possibly having made it, and that a second stop leaves the descriptor "
    "open before the `except`'s close only after a first stop before the hand-over, where v1.1004's and "
    "v1.1033's words, kept as they stand, gave neither clause a condition. No function or output changes.")
CLAUSE = (
    "v1.1040, docs and tests: DESIGN 4.3 says v1.1004's `EINTR` clause holds on a local file system and the "
    "open-descriptor clause after a first stop before the hand-over, where v1.1004's and v1.1033's words "
    "gave neither a condition (row STATS1d)")


def section_4_3():
    text = DESIGN.read_text(encoding="utf-8")
    return text, text[text.index("### 4.3 "):text.index("### 4.4 ")].split("\n")


def test_design_4_3_holds_v1_1040_after_v1_1033_and_before_v1_1006():
    text, lines = section_4_3()
    [at] = [i for i, x in enumerate(lines)
            if x.startswith("  - v1.1033 tests (tests/test_stats_save_words_v1_1033.py): ")]
    assert lines[at + 1:at + 1 + len(ITEMS)] == ITEMS
    assert lines[at + 1 + len(ITEMS)].startswith("- v1.1006 rows merged into a stats file (row CAL8, ")
    for x in ITEMS:
        assert text.count(x) == 1 and x.isascii() and not any(d in x for d in NO_DASH)
        assert len(x.encode("utf-8")) <= 6000


def test_the_words_item_gives_each_clause_its_condition():
    lines = section_4_3()[1]
    [words] = [x for x in lines if x.startswith("  - v1.1040 words (")]
    for c in CONDITIONS:
        assert words.count(c) == 1, c
    # nit 2: the EINTR clause and what rests on it; nit 4: the open-descriptor clause
    assert words.count("that `os.open` runs a signal handler only when its system call is interrupted, `EINTR`, "
                       "before it makes the file") == 1
    assert words.count("that from the instant the file is made `made` holds its descriptor") == 1
    assert words.count("the descriptor is left open too when the second stop comes before the `except`'s "
                       "`os.close`") == 1
    [record] = [x for x in lines if x.startswith("  - v1.1004 record: ")]
    [unchanged] = [x for x in lines if x.startswith("  - v1.1004 unchanged: ")]
    assert record.count("(`os.open` runs one only when its system call is interrupted, `EINTR`, before it makes "
                        "the file, ") == 1
    assert record.count("So from the instant the file is made `made` holds its descriptor") == 1
    assert unchanged.count("the descriptor left open too when the stop comes before the `except`'s `os.close` "
                           "(v1.1033)") == 1
    [v1_1033] = [x for x in lines if x.startswith("  - v1.1033 words (")]
    assert v1_1033.count("`os.open` past its `EINTR` retry") == 1


def test_v1_1004_and_v1_1033_items_keep_their_bytes():
    lines = section_4_3()[1]
    kept = [x for x in lines if x.startswith(("  - v1.1004 ", "  - v1.1033 "))]
    assert len(kept) == len(KEPT)
    for x, (start, digest) in zip(kept, KEPT):
        assert x.startswith(start) and hashlib.sha256(x.encode("utf-8")).hexdigest() == digest, start


def test_the_changelog_holds_v1_1040_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1040_and_the_status_line_leads_with_it until v1.1041 (row DOC117),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1040_and_its_clause_comes_second_in_the_status_line until v1.1044 (row ARGS4a),
    # whose clause made v1.1040's the line's last, and
    # test_the_changelog_holds_v1_1040_and_its_clause_ends_the_status_line until v1.1045 (row ARGS4b),
    # whose clause pushed v1.1040's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-161] == LINE
    assert changelog[-162].startswith("- v1.1039 (2026-12-19): ")
    assert changelog[-160].startswith("- v1.1041 (2026-12-19): ")  # from v1.1041 (row DOC117)
    assert sum(x.startswith("- v1.1040 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1040, " not in status and "(row STATS1d)" not in status  # from v1.1045 (row ARGS4b)
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1035, " not in status and "(row DOC116)" not in status
    assert "; v1.1036, " not in status and "(row ARGS3)" not in status  # from v1.1041 (row DOC117)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
