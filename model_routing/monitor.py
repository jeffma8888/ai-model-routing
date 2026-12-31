"""Per-attempt JSONL logging and cost and reliability reports."""

from __future__ import annotations

import gzip
import io
import json
import operator
import os
import re
import threading
import warnings
import zlib
from collections import deque
from math import ceil, fsum, isfinite, sqrt
from pathlib import Path
from typing import Dict, Iterable, List, Mapping, Optional, Sequence, Tuple, Union

from .budget import Budget, _instant
from .executor import _pair_splits
from .registry import Registry
from .router import NoModelClearsBar, Router
from .stats import _SIDE_TOTALS, Stats, _shown, items_needed, wilson_lower_bound
from .tasks import _MAX_TOKENS, Task, _shown_slice, _too_deep, is_slice_name

PathLike = Union[str, Path]

_GROUP_KEYS = ("model", "task", "flavor", "family")
# DESIGN 8.3 v1.934 (row REC1): the keys `report` sums from an attempt record, in 8.1's order, each with whether it
# is a token count (an int) or a cost or latency (a finite number)
_SUMMED = (("latency_ms", False), ("input_tokens", True), ("output_tokens", True), ("cost_usd", False),
           ("routing_cost_usd", False))
_SPENT = (("cost_usd", False),)   # the one of _SUMMED budget_report reads (DESIGN 8.3 v1.938)
# DESIGN 8.3 v1.947 (row REC21): the keys report checks, `attempt` first, which v1.579's fallback test reads as a count
# and report sums nothing from, then _SUMMED, in 8.1's order
_CHECKED = (("attempt", True),) + _SUMMED
NO_TAG = "(none)"

# DESIGN 8.1 v1.658 (row LOG1): the record format, the tables of 8.1 as code. Each list holds, in the order a
# record holds them, every key a record of its kind may hold, with its JSON types; a record holds some of them,
# in this order, and no other key. A record with a `budget_event` key is a budget record (v1.598). Not
# re-exported by model_routing/__init__.py: the tables are the format, these are the copy the tests check
# records against.
_S, _I, _N, _B, _O = ("string",), ("integer",), ("number",), ("boolean",), ("object",)
RECORD_KEYS = (
    ("ts", _S), ("call_id", _S), ("task", _S), ("flavor", _S), ("model", _S), ("family", _S),
    ("attempt", _I), ("final", _B), ("outcome", _S), ("error", ("string", "null")), ("latency_ms", _N),
    ("input_tokens", _I), ("output_tokens", _I), ("cached_input_tokens", _I), ("cache_write_tokens", _I),
    ("cost_usd", _N), ("routing_cost_usd", _N), ("pricing_basis", _S), ("below_bar", _B),
    ("below_bar_fallback", _B), ("basis", _S), ("pinned_by", _S), ("policy", _S), ("tags", _O),
    ("slice", ("string", "null")), ("session_id", _S), ("pair_id", _S), ("shadow", _B), ("checked", _B), ("cascade", _S),
    ("escalated", _B), ("procedure", _S), ("procedure_version", _S), ("model_calls", _I),
    ("tool_calls", ("integer", "null")), ("tool_cost_usd", ("number", "null")), ("root_input_tokens", _I),
    ("root_output_tokens", _I), ("leaf_input_tokens", _I), ("leaf_output_tokens", _I), ("budget_moves", ("array",)),
    ("throttled", _B), ("throttle_moves", ("array",)),  # DESIGN 8.1 v1.792
    ("health_moves", ("array",)),  # DESIGN 8.1 v1.836
    ("prompt_tokens", _I), ("prompt_tokens_estimated", _B), ("expected_cost_per_success_usd", ("number", "null")),
)
BUDGET_RECORD_KEYS = (
    ("ts", _S), ("call_id", _S), ("task", _S), ("policy", _S), ("tags", _O), ("pair_id", _S), ("shadow", _B),
    ("checked", _B), ("budget_event", _S), ("budget", _S), ("mode", _S), ("window", ("string", "null")),
    ("share", _N), ("model", _S), ("spent_usd", _N), ("held_usd", _N), ("estimate_usd", _N), ("limit_usd", _N),
    ("unbounded", _B),
)
# DESIGN 8.1 v1.687 (row DEL2): a record with an `advised_mode` key is a mode record, written by
# `Executor.record_mode`; every reader of a log drops it where it drops budget records (8.3 v1.687)
MODE_RECORD_KEYS = (
    ("ts", _S), ("call_id", _S), ("task", _S), ("flavor", _S), ("parent", _S), ("advised_mode", _S),
    ("actual_mode", _S), ("reason", _S), ("work_input_tokens", _I), ("tags", _O),
)
# DESIGN 8.1 v1.692 (row CACHE2a): a record with an `anomaly` key is an anomaly record, written only by a
# `Monitor` given `tasks` (8.2 v1.692); every reader of a log drops it where it drops mode records (8.3 v1.692)
ANOMALY_RECORD_KEYS = (
    ("ts", _S), ("call_id", _S), ("task", _S), ("model", _S), ("anomaly", _S), ("cache_hit_rate", _N),
    ("min_cache_hit_rate", _N), ("cache_miss_calls", _I), ("cached_input_tokens", _I),
    ("cache_counted_input_tokens", _I),
)
# DESIGN 8.1 v1.814 (row BUDGET4b): a record with a `throttle_event` key is a throttle record, written by an
# executor with a rate limiter for each call that raises its own `RateLimited`; every reader of a log drops it
# where it drops anomaly records
THROTTLE_RECORD_KEYS = (
    ("ts", _S), ("call_id", _S), ("task", _S), ("flavor", _S), ("policy", _S), ("tags", _O),
    ("throttle_event", _S), ("attempts", _I), ("throttle_moves", ("array",)),
    ("health_moves", ("array",)),  # DESIGN 8.1 v1.1103: only after a health rule skip
)
# DESIGN 8.1 v1.878 (row DEADLINE1b2): a record with a `deadline_event` key is a deadline record, written by `.call`
# under a monitor for each call whose whole-call deadline cut a route entry; every reader of a log drops it where it
# drops throttle records
DEADLINE_RECORD_KEYS = (
    ("ts", _S), ("call_id", _S), ("task", _S), ("flavor", _S), ("policy", _S), ("tags", _O),
    ("deadline_event", _S), ("deadline_s", _N), ("elapsed_s", _N), ("deadline_cut", ("array",)),
)


def _logged_call(rec) -> bool:
    """Neither a budget record (8.1 v1.598), a mode record (8.1 v1.687), an anomaly record (8.1 v1.692), a
    throttle record (8.1 v1.814) nor a deadline record (8.1 v1.878)."""
    return ("budget_event" not in rec and "advised_mode" not in rec and "anomaly" not in rec
            and "throttle_event" not in rec and "deadline_event" not in rec)


class Monitor:
    r"""Collects attempt records in memory (by default) and optionally appends them to a JSONL file.

    One monitor may be shared by the threads of a process (DESIGN 8.2 v1.616): ``record`` holds a
    lock from its append to ``records`` (when it keeps them) through the close of the file, so each
    record is one whole line and ``records`` and the file hold the records in one order. Two
    monitors on one path, or two processes, are not guarded by it.

    ``keep_records=False`` (keyword-only, DESIGN 8.2 v1.656) writes each record to the file alone
    and leaves ``records`` the empty list it starts as, so a monitor that runs for a service's life
    holds no record in memory; read the file with ``load_logs([path])`` for ``report``, which leaves
    out a last line the monitor is still writing, where ``load_records`` refuses it (DESIGN 8.2
    v1.952). Without a path it would keep no record anywhere, so it raises ``ValueError``, as does a
    value that is not a bool.

    ``tasks`` (keyword-only, DESIGN 8.2 v1.692), None or a mapping of task names to ``Task``, of which
    ``.tasks`` holds a new dict, turns on the cache-miss check: per task with a ``min_cache_hit_rate`` and
    model, the cached and input tokens of the last ``cache_miss_calls`` attempt records that carry a
    ``cached_input_tokens`` count; when a full window's rate, cached over input tokens, is under the floor,
    ``record`` writes one anomaly record right after the attempt record, once per run of misses, and then,
    with its lock released, calls ``on_anomaly`` with a copy. An exception from it propagates.

    From v1.1110 (DESIGN 8.2) each key of ``tasks`` is its task's ``name``, as a ``Router`` asks (5.2 v1.1082), else a
    ``ValueError`` when the monitor is built, and the mapping's ``items()`` is read once, so ``.tasks`` holds the
    pairs checked.

    An ``OSError`` from opening, writing or closing the file for one record (DESIGN 8.2 v1.951) is caught under the
    lock: ``.write_errors`` gains 1 and ``.last_write_error`` holds it, and ``record`` goes on as if the line were
    written, so a log that cannot be written never makes an executor call lose the answer its provider gave.
    ``raise_write_errors=True`` (keyword-only) counts it and then raises it, as before v1.951; a value that is not a
    bool raises ``ValueError``. A record ``json.dumps`` cannot encode raises its ``TypeError`` before the file is
    opened.

    From v1.954 (DESIGN 8.2, row LOG4), when the file holds bytes and its last is neither ``\n`` nor ``\r``, a line
    a crash or a failed write cut, ``record`` writes the mark U+0018 and ``\n`` ahead of the record's line, in the
    same write, so ``load_logs`` can leave the cut line out and read the records after it.

    From v1.973 (DESIGN 8.2, row LOG6j), when the file's first two bytes are 0x1f 0x8b, a gzip-compressed log,
    ``record`` writes nothing to it and counts the write as an ``OSError`` above, raised only under
    ``raise_write_errors=True``, so the file keeps its bytes and its readers read it as before; the check reads those
    two bytes in the open that reads the last byte.
    """

    def __init__(self, path: Optional[PathLike] = None, *, keep_records: bool = True,
                 tasks: Optional[Mapping[str, Task]] = None, on_anomaly=None, raise_write_errors: bool = False):
        if not isinstance(keep_records, bool):
            raise ValueError(f"keep_records must be a bool, got {_shown(keep_records)}")
        if not keep_records and path is None:
            raise ValueError("keep_records=False needs a path: a monitor with neither would keep no "
                             "record anywhere")
        pairs = tuple(tasks.items()) if isinstance(tasks, Mapping) else None  # DESIGN 8.2 v1.1110: read once
        if tasks is not None and (pairs is None or not all(
                isinstance(name, str) and isinstance(task, Task) for name, task in pairs)):
            raise ValueError(f"tasks must be None or a mapping of str to Task, got {type(tasks).__name__}")
        for key, task in pairs or ():  # DESIGN 8.2 v1.1110: each keyed by its task's name, as 5.2 v1.1082 asks
            if key != task.name:
                raise ValueError(f"tasks key {_shown(key)} is not its task's name {_shown(task.name)}")
        if on_anomaly is not None and not callable(on_anomaly):
            raise ValueError(f"on_anomaly must be None or a callable, got {type(on_anomaly).__name__}")
        if on_anomaly is not None and tasks is None:
            raise ValueError("on_anomaly needs tasks: a monitor without them flags nothing")
        if not isinstance(raise_write_errors, bool):  # DESIGN 8.2 v1.951
            raise ValueError(f"raise_write_errors must be a bool, got {_shown(raise_write_errors)}")
        self.path = Path(path) if path is not None else None
        self.keep_records = keep_records
        self.records: List[dict] = []
        self._lock = threading.Lock()
        self.tasks = None if tasks is None else dict(pairs)  # DESIGN 8.2 v1.692; the checked pairs from v1.1110
        self.on_anomaly = on_anomaly
        self.raise_write_errors = raise_write_errors  # DESIGN 8.2 v1.951
        self.write_errors = 0
        self.last_write_error: Optional[OSError] = None
        self._windows: Dict[Tuple[str, str], deque] = {}
        self._disarmed: set = set()

    def record(self, rec: dict) -> None:
        """Store one attempt record (unless ``keep_records`` is False) and append it to the log file
        when set, under the lock, then any anomaly record it tips (DESIGN 8.2 v1.692)."""
        watch = self._watched(rec)  # a bad count raises here, before the record is stored
        anomaly = None
        with self._lock:
            self._write(rec)
            if watch is not None:
                anomaly = self._step(rec, *watch)
                if anomaly is not None:
                    self._write(anomaly)
        if anomaly is not None and self.on_anomaly is not None:  # the lock released
            self.on_anomaly(dict(anomaly))

    def _write(self, rec: dict) -> None:
        if self.keep_records:
            self.records.append(rec)
        if self.path is not None:
            line = json.dumps(rec) + "\n"  # DESIGN 8.2 v1.951: a record it cannot encode raises before the open
            packed, cut = _file_ends(self.path)  # DESIGN 8.2 v1.954 and v1.973: one open reads both
            if cut:  # DESIGN 8.2 v1.954: end a cut line once, in the same write as the record's
                line = _MARK + "\n" + line
            try:
                if packed:  # DESIGN 8.2 v1.973: a plain line appended would leave a gzip file unreadable
                    raise OSError(f"{self.path}: a gzip-compressed log (its first two bytes are 0x1f 0x8b), to which "
                                  "a Monitor appends no plain line")
                with self.path.open("a", encoding="utf-8") as handle:
                    handle.write(line)
            except OSError as exc:  # DESIGN 8.2 v1.951: counted under the lock, raised only on request
                self.write_errors += 1
                self.last_write_error = exc
                if self.raise_write_errors:
                    raise

    def _watched(self, rec: dict):
        """The window key, counts and task an attempt record of a floored task adds, else None."""
        name = rec.get("task") if self.tasks is not None and _logged_call(rec) else None
        task = self.tasks.get(name) if isinstance(name, str) else None
        if task is None or task.min_cache_hit_rate is None or "cached_input_tokens" not in rec:
            return None
        where = f"call_id {_shown(rec.get('call_id'))}: "
        model, size, cached = rec.get("model"), rec.get("input_tokens"), rec["cached_input_tokens"]
        if not isinstance(model, str):
            raise ValueError(f"{where}model must be a str, got {_shown(model)}")
        if isinstance(size, bool) or not isinstance(size, int) or size < 0:
            raise ValueError(f"{where}input_tokens must be an integer >= 0, got {_shown(size)}")
        if isinstance(cached, bool) or not isinstance(cached, int) or not 0 <= cached <= size:
            raise ValueError(f"{where}cached_input_tokens must be an integer from 0 to its input_tokens "
                             f"({_shown(size)}), got {_shown(cached)}")
        return (name, model), cached, size, task

    def _step(self, rec: dict, key, cached: int, size: int, task: Task) -> Optional[dict]:
        """Add one attempt to its window, under the lock; the anomaly record it tips, else None."""
        window = self._windows.setdefault(key, deque(maxlen=task.cache_miss_calls))
        window.append((cached, size))
        hit, counted = sum(c for c, _ in window), sum(s for _, s in window)
        if len(window) < task.cache_miss_calls or counted == 0:
            return None
        rate = hit / counted
        if rate >= task.min_cache_hit_rate:
            self._disarmed.discard(key)
            return None
        if key in self._disarmed:
            return None
        self._disarmed.add(key)
        out = {name: rec[name] for name in ("ts", "call_id") if isinstance(rec.get(name), str)}
        out.update(task=key[0], model=key[1], anomaly="cache_miss", cache_hit_rate=round(rate, 6),
                   min_cache_hit_rate=task.min_cache_hit_rate, cache_miss_calls=task.cache_miss_calls,
                   cached_input_tokens=hit, cache_counted_input_tokens=counted)
        return out


_MARK = "\x18"  # DESIGN 8.2 v1.954: U+0018 (CANCEL), which ``json.dumps`` writes only as a ``\u`` escape
_NOT_UTF8 = re.compile("[\udc80-\udcff]")  # DESIGN 8.2 v1.960: a byte ``surrogateescape`` read as no UTF-8
_GZIP_START = b"\x1f\x8b"  # DESIGN 8.2 v1.966: the first two bytes of a gzip file
_GZIP_ERRORS = (EOFError, gzip.BadGzipFile, zlib.error)  # DESIGN 8.2 v1.966: a gzip stream not readable whole
_BOM = "\ufeff"  # DESIGN 8.2 v1.981: the UTF-8 byte order mark, 0xef 0xbb 0xbf decoded, read past at a text's start


def _file_ends(path: Path) -> Tuple[bool, bool]:
    r"""``(packed, cut)`` for the file at ``path``, from one open: ``packed`` when its first two bytes are 0x1f 0x8b,
    the reader's ``_GZIP_START`` (DESIGN 8.2 v1.973), and ``cut`` when it holds bytes and its last byte is neither
    ``\n`` nor ``\r`` (DESIGN 8.2 v1.954). A file that is missing, empty or cannot be read is ``(False, False)``, so
    the append alone decides ``.write_errors``."""
    try:
        with open(path, "rb") as handle:  # read in binary, so no line end is translated
            if handle.seek(0, os.SEEK_END) == 0:  # a stream that cannot seek raises here, before any read
                return False, False
            handle.seek(-1, os.SEEK_END)
            cut = handle.read(1) not in (b"\n", b"\r")
            handle.seek(0)
            return handle.read(2) == _GZIP_START, cut
    except OSError:
        return False, False


def load_records(path: PathLike) -> List[dict]:
    """Read a JSONL file of objects, skipping blank lines.

    A line that is not valid JSON, or not a JSON object, or, from v1.960, whose bytes are not
    UTF-8 (DESIGN 8.2), raises ``ValueError`` naming ``<path>:<line number>``. From v1.966 a file
    whose first two bytes are 0x1f 0x8b is read as gzip-compressed text by the same rules, and one
    whose gzip stream cannot be read whole raises ``ValueError`` naming the file (DESIGN 8.2). From v1.981 a
    UTF-8 byte order mark at the start of the file's text, plain or gzip-compressed, is read past, every line
    keeping its number, and one at the start of a later line is refused naming that line (DESIGN 8.2).
    """
    return [value for _, value in _numbered_objects(path)]


def load_logs(paths: Sequence[PathLike]) -> List[dict]:
    """Read many monitor logs as one record stream, in the order given (DESIGN 8.2 v1.620).

    ``paths`` is a non-empty list or tuple of paths, each read with ``load_records``' rules; a
    ``call_id`` in two files is one call's records (a log rotated between two of its attempts),
    so give a rotated log's files in the order they were written. A record equal to a record of an earlier file,
    compared as ``json.dumps(record, sort_keys=True)``, raises ``ValueError`` naming both
    ``<path>:<line number>``s: one attempt in two files is a log given twice or a copy of one.
    No record is compared with another of its own file, so ``load_logs([path])`` is
    ``load_records(path)`` for a file whose last line is whole and that holds no line ending with the mark
    of v1.954 (below), a line ``load_records`` refuses.

    From v1.952 (DESIGN 8.2, row LOG2) a file's last line that has no line end and is no JSON, a write in progress
    or one a crash cut, is left out of every file given, where ``ValueError`` refused the whole log, and once the
    files are read ``warnings.warn`` names it in a ``UserWarning``, ``<path>:<line number>: left out a last line
    with no line end that is no JSON, read as a write in progress: <the JSON error>``. ``load_records`` still
    refuses such a line. A read that raises warns of no line it left out.

    From v1.954 (DESIGN 8.2, row LOG4) a line that ends with the mark a ``Monitor`` writes ahead of its record's line
    when it finds its file cut is read as that cut last line was: the text before the mark is left out and named when
    it is no JSON (``<path>:<line number>: left out a cut line a later write ended with the mark, read as a write a
    crash cut: <the JSON error>``), read as a record when it is a JSON object, skipped when blank. A line that is no
    JSON and holds no mark is still refused.

    From v1.960 (DESIGN 8.2, row LOG5) a line whose bytes are not UTF-8 is refused wherever it is, a cut last line
    or a marked one too, by a ``ValueError`` naming ``<path>:<line number>`` and its first bad byte, since a
    ``Monitor`` writes ASCII.

    From v1.966 (DESIGN 8.2, row LOG6) a file whose first two bytes are 0x1f 0x8b, as a rotation that compresses a
    log's older files leaves, is read as gzip-compressed text by every rule above, its line numbers counted in that
    text, and one whose gzip stream cannot be read whole raises ``ValueError``, ``<path>: a gzip-compressed file that
    cannot be read after line <n>: <the error>``, ``<n>`` the lines read before the error. A ``Monitor`` never writes
    gzip.

    From v1.981 (DESIGN 8.2, row LOG8) a UTF-8 byte order mark at the start of a file's text, plain or
    gzip-compressed, is read past before any check of line 1, as RFC 8259 section 8.1 lets a JSON parser do, so
    each file of a rotation may start with one; a mark at the start of a later line, as ``cat`` of two such files
    gives, is refused or left out naming its line by the rules above. A ``Monitor`` writes no mark.
    """
    cut: List[str] = []
    records = [value for _, value in _placed_logs(paths, cut)]
    for message in cut:
        warnings.warn(message, UserWarning, stacklevel=2)
    return records


def _placed_logs(paths: Sequence[PathLike], cut: Optional[List[str]] = None) -> List[Tuple[str, dict]]:
    """``load_logs``' records in its order, by its rules and checks, each as ``(<path>:<line number>, record)``, so
    ``model-routing report`` can name the log file and line of a record ``report`` refuses (DESIGN 10 v1.939, row
    REC3). With ``cut``, a list, each file's cut last line is left out and its message appended (DESIGN 8.2
    v1.952); without it such a line raises, as ``load_records`` does."""
    if not isinstance(paths, (list, tuple)) or not paths \
            or not all(isinstance(path, (str, Path)) for path in paths):
        raise ValueError(f"paths must be a non-empty list or tuple of paths, got {_shown(paths)}")
    records: List[Tuple[str, dict]] = []
    earlier: Dict[str, str] = {}
    compare = len(paths) > 1
    for path in paths:
        here: Dict[str, str] = {}
        for number, value in _numbered_objects(path, cut):
            if compare:
                key = json.dumps(value, sort_keys=True)
                if key in earlier:
                    raise ValueError(f"{path}:{number}: the same record as {earlier[key]}: a log "
                                     f"given twice, or a copy of one, would count it twice")
                here.setdefault(key, f"{path}:{number}")
            records.append((f"{path}:{number}", value))
        for key, where in here.items():
            earlier.setdefault(key, where)
    return records


def _numbered_objects(path: PathLike, cut: Optional[List[str]] = None):
    r"""Yield ``(line number, object)`` for each non-blank line of a JSONL file of objects. With ``cut``, a list, a
    last line with no line end that is no JSON is left out and its message appended (DESIGN 8.2 v1.952): the file
    is read in text mode, so ``\r\n`` and ``\r`` read as ``\n`` and only the file's last line can lack one. With
    ``cut``, a line that ends with the mark is read by the text before it (DESIGN 8.2 v1.954). A line whose bytes
    are not UTF-8 raises ``ValueError`` naming its first bad byte, with ``cut`` or not (DESIGN 8.2 v1.960):
    ``surrogateescape`` reads each bad byte as one character. A file whose first two bytes are 0x1f 0x8b is read
    through ``gzip`` by the same rules, and a gzip stream that cannot be read whole raises ``ValueError`` naming the
    file and the lines read before the error (DESIGN 8.2 v1.966): one ``peek`` reads those bytes, nothing consumed.
    The text is decoded as ``utf-8``, which keeps a byte order mark, and ``_numbered_lines`` drops one from the start
    of line 1 (DESIGN 8.2 v1.981): ``utf-8-sig`` would drop it too, but drops a mark cut at the end of a file with
    no error, where the check of a byte that is not UTF-8 names it."""
    with Path(path).open("rb") as raw:
        packed = raw.peek(2)[:2] == _GZIP_START
        with io.TextIOWrapper(gzip.GzipFile(fileobj=raw) if packed else raw, encoding="utf-8",
                              errors="surrogateescape") as handle:
            yield from _numbered_lines(path, handle, packed, cut)


def _numbered_lines(path: PathLike, handle, packed: bool, cut: Optional[List[str]]):
    """``_numbered_objects``' rules on the lines of ``handle``, the text of the file at ``path``; ``packed`` when that
    text is read through ``gzip`` (DESIGN 8.2 v1.966)."""
    lines, number = iter(handle), 0
    while True:
        try:
            line = next(lines)
        except StopIteration:
            return
        except _GZIP_ERRORS as exc:
            if not packed:
                raise
            raise ValueError(f"{path}: a gzip-compressed file that cannot be read after line {number}: "
                             f"{exc}") from None
        number += 1
        if number == 1 and line.startswith(_BOM):  # DESIGN 8.2 v1.981: RFC 8259 section 8.1 lets a parser pass it
            line = line[len(_BOM):]
        if not line.isascii():
            found = _NOT_UTF8.search(line)
            if found is not None:
                offset = len(line[:found.start()].encode("utf-8"))
                raise ValueError(f"{path}:{number}: not UTF-8: byte 0x{ord(found.group()) - 0xDC00:02x} at "
                                 f"offset {offset} of the line")
        if not line.strip():
            continue
        text = line[:-1] if line.endswith("\n") else line
        marked = cut is not None and text.endswith(_MARK)  # DESIGN 8.2 v1.954
        if marked:
            line = text[:-1]
            if not line.strip():
                continue
        try:
            value = _line_value(line)
        except ValueError as exc:
            if marked:
                cut.append(f"{path}:{number}: left out a cut line a later write ended with the mark, read as a "
                           f"write a crash cut: {exc}")
                continue
            if cut is not None and not line.endswith("\n"):
                cut.append(f"{path}:{number}: left out a last line with no line end that is no JSON, read as "
                           f"a write in progress: {exc}")
                continue
            raise ValueError(f"{path}:{number}: invalid JSON: {exc}") from None
        if not isinstance(value, dict):
            raise ValueError(f"{path}:{number}: expected a JSON object, "
                             f"got {type(value).__name__}")
        yield number, value


def _line_value(line: str):
    """``json.loads(line)``, with a ``RecursionError`` of the decoder, a line nested deeper than it reads, raised as
    ``ValueError("nested too deep")``, so ``_numbered_lines`` refuses such a line, or leaves it out as a cut or
    marked line, as any other line that is no JSON (DESIGN 8.2 v1.1056, row JSON3). The decoder's own message is not
    kept: it differs by Python version, as does the depth it gives up at. From v1.1060 a line whose value holds lists
    and objects more than 1,000 deep raises that ``ValueError`` too, by 4.8's ``_too_deep`` (DESIGN 8.2 v1.1060, row
    JSON5)."""
    try:
        value = json.loads(line)
    except RecursionError:
        raise ValueError("nested too deep") from None
    if _too_deep(line, value):  # DESIGN 8.2 v1.1060 (row JSON5)
        raise ValueError("nested too deep")
    return value


def load_audits(path: PathLike) -> Dict[str, bool]:
    """Read a JSONL file of audits into ``{call_id: correct}``, in file order (DESIGN 8.2, v1.569).

    Each non-blank line is an object with ``call_id`` (a non-empty string) and ``correct`` (a JSON
    boolean); other keys are ignored. A bad line, or a ``call_id`` an earlier line gave, raises
    ``ValueError`` naming ``<path>:<line number>``. From v1.981 a UTF-8 byte order mark at the start of the
    file's text is read past, as ``load_records`` reads it (DESIGN 8.2).
    """
    audits: Dict[str, bool] = {}
    for number, value in _numbered_objects(path):
        call_id, correct = value.get("call_id"), value.get("correct")
        if not isinstance(call_id, str) or not call_id:
            raise ValueError(f"{path}:{number}: call_id must be a non-empty string, got {_shown(call_id)}")
        if not isinstance(correct, bool):
            raise ValueError(f"{path}:{number}: correct must be true or false, got {_shown(correct)}")
        if call_id in audits:
            raise ValueError(f"{path}:{number}: call_id {_shown(call_id)} is audited twice")
        audits[call_id] = correct
    return audits


def _grouper(by: str):
    if not isinstance(by, str):  # DESIGN 8.3 v1.1140: where by.startswith raised an error naming no argument
        raise ValueError(f"unknown report key {_shown(by)}; use model, task, flavor, family, pricing_basis, "
                         "basis, pinned_by, policy or tag:<key>")
    if by in _GROUP_KEYS:
        return lambda rec: str(rec.get(by))
    if by == "pricing_basis":  # DESIGN 8.3 v1.584: only a self-hosted model's records hold it
        return lambda rec: str(rec.get(by, "list"))
    if by == "basis":  # DESIGN 8.3 v1.640: measured, prior or, from v1.639, pinned
        return lambda rec: str(rec.get(by))
    if by in ("pinned_by", "policy"):  # DESIGN 8.3 v1.640 and v1.643: only some calls' records hold them
        return lambda rec: NO_TAG if rec.get(by) is None else str(rec[by])
    if by.startswith("tag:") and len(by) > 4:
        key = by[4:]
        return lambda rec: (rec.get("tags") or {}).get(key, NO_TAG)
    raise ValueError(f"unknown report key {_shown(by)}; use model, task, flavor, family, pricing_basis, "
                     "basis, pinned_by, policy or tag:<key>")


def _check_tag(place: int, rec, key: str) -> None:
    """Refuse a record ``report`` groups by ``tag:<key>`` whose ``tags`` is neither absent, None nor a mapping, or
    whose tag ``key`` is present and no ``str``, at its place among the records given, before any row is built (DESIGN
    8.3 v1.1075, row TAG1b), where a sort or hash error named no record. A record that is no mapping is left to the
    caller (row REC16)."""
    tags = rec.get("tags") if isinstance(rec, Mapping) else None
    if tags is not None and not isinstance(tags, Mapping):
        raise ValueError(f"record {place} (call_id {_shown(rec.get('call_id'))}): tags must be None or a mapping, "
                         f"got {_shown(tags)}")
    if tags is not None and key in tags and not isinstance(tags[key], str):
        raise ValueError(f"record {place} (call_id {_shown(rec.get('call_id'))}): tag {_shown(key)} must be a str, "
                         f"got {_shown(tags[key])}")


def _entry(rec: dict) -> object:
    """The route entry a record belongs to, read from the record alone (DESIGN 8.3 v1.579)."""
    if "cascade" in rec:
        return rec.get("cascade")
    if "procedure" in rec and "model_calls" not in rec:   # a model call of the procedure
        return f"proc:{rec.get('procedure')}@{rec.get('procedure_version')}+{rec.get('model')}"
    return rec.get("model")               # a closing record's model is the procedure's .id


def _key(rec: dict) -> object:
    """The record's ``call_id`` in a tuple, or ``None`` when it cannot be a dict key (a JSON
    array or object), so that record matches no other (DESIGN 8.3 v1.579)."""
    call_id = rec.get("call_id")
    try:
        hash(call_id)
    except TypeError:
        return None
    return (call_id,)


def _can_be_key(value: object) -> bool:
    """Whether ``value`` can be a dict key; a JSON array or object cannot (DESIGN 8.3 v1.930)."""
    try:
        hash(value)
    except TypeError:
        return False
    return True


def _is_fallback(rec: dict, first: Dict[object, object]) -> bool:
    """Whether a final record ends its call on another route entry than its first record."""
    if int(rec.get("attempt", 0)) <= 0:
        return False
    if "cascade" not in rec and "procedure" not in rec:
        return True                       # a plain entry writes one record (v1.577's count)
    key = _key(rec)
    return key is None or key not in first or first[key] != _entry(rec)


def _nearest_rank(sorted_values: List[float], q: float) -> Optional[float]:
    if not sorted_values:
        return None
    index = max(0, ceil(q * len(sorted_values)) - 1)
    return sorted_values[index]


def report(records: Iterable[dict], by: str = "model",
           audits: Optional[Mapping[str, bool]] = None, cache: bool = False,
           shadow: bool = False, anomalies: bool = False,
           registry: Optional[Registry] = None, rate_limited: bool = False,
           deadline_cut: bool = False, sides: bool = False) -> List[dict]:
    """Aggregate attempt records by ``by``.

    ``by`` is ``model``, ``task``, ``flavor``, ``family``, ``pricing_basis``, ``basis``,
    ``pinned_by``, ``policy`` or ``tag:<key>``; ``basis`` puts a pinned call's records (``basis``
    ``pinned``) apart from the routed ones and ``pinned_by`` gives one row per pin tag, the records
    of a call that is not pinned under ``(none)`` (DESIGN 8.3 v1.640); ``policy`` gives one row per
    policy label, the records of a call under no policy under ``(none)`` (v1.643).

    From v1.1140 (DESIGN 8.3, row REPBY1) a ``by`` that is no ``str`` raises ``ValueError`` in the words an
    unknown ``str`` key gets, the value shown by its ``repr``, where it ended in a bare ``AttributeError`` or
    ``TypeError``; a ``str`` subclass is taken, and every refusal that shows ``by`` shows it by ``_shown``.

    Attempt-level sums use each attempt; call-level counts (``calls``,
    ``failed_calls``, ``fallback_calls``) use the group of the call's final
    attempt. ``below_bar_calls`` (the last key) counts the calls whose final
    attempt is ``ok`` on a model under the bar: its record's ``below_bar`` or
    ``below_bar_fallback`` is true (DESIGN 8.1, 8.3, v1.203). Rows are sorted
    by descending ``cost_usd``, then ``group``.

    A call counts in ``fallback_calls`` when its final record belongs to another
    route entry than its first record, the latest record with its ``call_id`` and
    ``attempt`` 0 at or before it, so a cascade that handed up or a procedure that
    made model calls is no fallback as the first entry (DESIGN 8.3 v1.579).

    With ``audits`` (``{call_id: correct}``, ``load_audits``) each row also gains
    ``audited_calls``, ``correct_calls``, ``cost_per_success_usd`` and
    ``successes_per_100k_tokens`` (DESIGN 8.3, v1.569): every attempt of the group's calls over
    the calls whose final attempt is ``ok`` and audited ``True``, ``None`` until every call of the
    group is audited.

    With ``cache=True`` each row also gains, last, ``cached_input_tokens``,
    ``cache_counted_input_tokens`` and ``cache_hit_rate`` (DESIGN 8.3, v1.590): the group's
    attempts that carry a ``cached_input_tokens`` count, their cached and their input tokens, and
    the first over the second, ``None`` when no attempt of the group carries the count or their
    input sums to 0. An attempt without the count is unknown, never a miss, and
    ``cache_write_tokens`` enters no part of the rate.

    With ``shadow=True`` (DESIGN 8.3, v1.611) a shadow record, one whose ``shadow`` is JSON
    ``true`` (7 v1.607), enters none of the keys above, so they read the routed records alone, and
    each row gains, last, ``shadow_calls``, ``shadow_failed_calls`` and ``shadow_cost_usd``, read from
    the group's shadow records alone; a group that only shadow records reach has a row of routed
    zeros. A ``shadow`` that is not a ``bool`` raises ``ValueError`` before any record is read.

    With ``anomalies=True`` (DESIGN 8.3, v1.693) each row gains, last, ``cache_miss_anomalies``, the
    group's records whose ``anomaly`` is ``"cache_miss"`` (8.1 v1.692), which enter no other key; a
    group that only they reach has a row of zeros. Only ``by`` ``model`` or ``task`` is allowed, since
    an anomaly record holds no other group key, and an ``anomalies`` that is not a ``bool`` raises
    ``ValueError``, each before any record is read.

    With ``registry`` (DESIGN 8.3, v1.729) each row gains, last, ``cost_at_current_prices_usd``,
    ``unpriced_attempts`` and ``unpriced_models``, read from the records ``cost_usd`` reads: each
    record's ``Model.cost`` at that registry's prices with its own logged token counts, ``None``
    when any record of the group has a ``model`` the registry lacks, those records counted and their
    models named, never priced at zero. From v1.930 a ``model`` that cannot be a dict key, a JSON array
    or object, is one the registry lacks, named by ``str``. A ``registry`` that is not a ``Registry``
    raises ``TypeError`` before any record is read.

    With ``rate_limited=True`` (DESIGN 8.3, v1.815) each row gains ``rate_limited_calls``, right before
    the three ``registry`` keys, the group's throttle records whose ``throttle_event`` is ``"refused"``
    (8.1 v1.814), each a call a ``RateLimited`` ended, which enter no other key; a group that only they
    reach has a row of zeros. Only ``by`` ``task``, ``flavor``, ``policy`` or ``tag:<key>`` is allowed,
    since a throttle record holds no other group key, and a ``rate_limited`` that is not a ``bool`` raises
    ``ValueError``, each before any record is read.

    With ``deadline_cut=True`` (DESIGN 8.3, v1.892) each row gains ``deadline_cut_calls``, right after
    ``rate_limited_calls`` when it is asked for and before the three ``registry`` keys: the distinct ``call_id``
    values among the group's deadline records whose ``deadline_event`` is ``"cut"`` (8.1 v1.878), each a call
    a whole-call deadline ended, which enter no other key; a ``call_id`` that cannot be a dict key matches no
    other (v1.579), and a group that only they reach has a row of zeros. Only ``by`` ``task``, ``flavor``,
    ``policy`` or ``tag:<key>`` is allowed, since a deadline record holds no other group key, and a
    ``deadline_cut`` that is not a ``bool`` raises ``ValueError``, each before any record is read.

    With ``sides=True`` (DESIGN 8.3, v1.923) each row gains five keys, after ``deadline_cut_calls`` when it is
    asked for and before the three ``registry`` keys: ``pair_attempts``, the group's side records, and
    ``root_input_tokens``, ``root_output_tokens``, ``leaf_input_tokens`` and ``leaf_output_tokens``, their sums over
    them, read from the records ``input_tokens`` reads. A side record holds all four, each an ``int`` that is not a
    ``bool``, at least 0, as each attempt record of ``Executor.call_pair`` and of ``Executor.call_delegated`` given
    a ``harness`` does (8.1 v1.678, 7 v1.685); any other record adds 0, so a group with no side record has 0 in
    all five. A ``sides`` that is not a ``bool`` raises ``ValueError`` before any record is read.

    With ``sides=True`` and a ``registry`` (DESIGN 8.3, v1.925) each row gains three more keys, right after those five
    and before the three ``registry`` keys: ``root_cost_usd`` and ``leaf_cost_usd``, the ``math.fsum`` over the group's
    side records of each side's ``Model.cost`` at its two side counts, rounded to 6 decimals, and
    ``unpriced_pair_attempts``, the side records with no sides to price. A side record's root and leaf are the two
    registry IDs its ``model`` splits into at exactly one ``+``, as ``Executor.call_delegated`` given a ``harness``
    finds a route entry's (7 v1.685); a ``model`` that is no ``str``, is a registry ID, or splits no way or more than
    one way has no sides to price, and both costs are ``None`` while any record of the group is such. No cache count
    is read, since a pair's are not per side.

    From v1.934 (DESIGN 8.3, row REC1) each attempt record, routed or shadow, is checked before any row is built: of
    ``latency_ms``, ``input_tokens``, ``output_tokens``, ``cost_usd`` and ``routing_cost_usd``, each it holds is an
    ``int`` that is not a ``bool``, at least 0 (the two token counts), or a finite number that is not a ``bool``, at
    least 0 (the other three), or ``ValueError`` names the first record that holds another value by its place in
    ``records`` from 0, every record counted, its ``call_id``, the key and the value. A key it lacks reads as 0.
    From v1.935 (DESIGN 8.3, row REC4) an ``int`` too large for a float is no finite number, so such a cost or
    latency is refused too, where it raised ``OverflowError``.
    From v1.936 (DESIGN 8.3, row REC6) each ``math.fsum`` of costs totals ``inf`` past the largest float, as
    ``cost_usd`` does, and with a ``registry`` a token count too large for a float is refused by name before it is
    priced, where each raised ``OverflowError``.
    From v1.947 (DESIGN 8.3, row REC21) ``attempt`` is checked too, first, as a token count is, where v1.579's fallback
    test read it with ``int()`` on a final record, after the check, raising an error that named no record, or reading
    ``true`` or ``"1"`` as attempt 1.
    """
    if not isinstance(shadow, bool):
        raise ValueError(f"shadow must be True or False, got {_shown(shadow)}")
    if not isinstance(anomalies, bool):
        raise ValueError(f"anomalies must be True or False, got {_shown(anomalies)}")
    if not isinstance(rate_limited, bool):   # DESIGN 8.3 v1.815: after the anomalies check
        raise ValueError(f"rate_limited must be True or False, got {_shown(rate_limited)}")
    if not isinstance(deadline_cut, bool):   # DESIGN 8.3 v1.892: after the rate_limited check
        raise ValueError(f"deadline_cut must be True or False, got {_shown(deadline_cut)}")
    if not isinstance(sides, bool):   # DESIGN 8.3 v1.923: after the deadline_cut check
        raise ValueError(f"sides must be True or False, got {_shown(sides)}")
    if registry is not None and not isinstance(registry, Registry):   # DESIGN 8.3 v1.729
        raise TypeError(f"registry must be a Registry or None, got {type(registry).__name__}")
    group_of = _grouper(by)
    if anomalies and by not in ("model", "task"):
        raise ValueError("anomalies=True groups by model or task alone, since an anomaly record holds no other "
                         f"key report groups by, got by={_shown(by)}")  # DESIGN 8.3 v1.1140: by _shown
    if rate_limited and by not in ("task", "flavor", "policy") and not by.startswith("tag:"):   # v1.815
        raise ValueError("rate_limited=True groups by task, flavor, policy or tag:<key> alone, since a throttle "
                         f"record holds no other key report groups by, got by={_shown(by)}")
    if deadline_cut and by not in ("task", "flavor", "policy") and not by.startswith("tag:"):   # v1.892
        raise ValueError("deadline_cut=True groups by task, flavor, policy or tag:<key> alone, since a deadline "
                         f"record holds no other key report groups by, got by={_shown(by)}")
    tag = by[4:] if by.startswith("tag:") else None   # DESIGN 8.3 v1.1075: _grouper refused a bare "tag:"
    kept: List[dict] = []
    flagged: List[dict] = []
    refused: List[dict] = []
    cuts: List[dict] = []
    for place, rec in enumerate(records):  # DESIGN 8.3 v1.598, v1.687, v1.692; v1.693 keeps cache_miss records apart
        if _logged_call(rec):
            _check_summed(place, rec)  # v1.934: at its place among the records given, before any row is built
            kept.append(rec)
        elif anomalies and rec.get("anomaly") == "cache_miss":
            flagged.append(rec)
        elif rate_limited and rec.get("throttle_event") == "refused":   # v1.815: kept apart, as v1.693's
            refused.append(rec)
        elif deadline_cut and rec.get("deadline_event") == "cut":   # v1.892: kept apart, as v1.815's
            cuts.append(rec)
        else:
            continue
        if tag is not None:   # v1.1075: each record it groups, after v1.934's check of it
            _check_tag(place, rec, tag)
    records = kept
    shadows: List[dict] = []
    if shadow:  # DESIGN 8.3 v1.611: only a JSON true marks a shadow record
        shadows = [rec for rec in records if rec.get("shadow") is True]
        records = [rec for rec in records if rec.get("shadow") is not True]
    groups: Dict[str, dict] = {}
    latencies: Dict[str, List[float]] = {}
    under: Dict[str, int] = {}
    first: Dict[object, object] = {}

    def row_of(group: str) -> dict:
        row = groups.get(group)
        if row is None:
            row = groups[group] = {
                "group": group, "attempts": 0, "ok": 0, "errors": 0, "invalid": 0,
                "input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0,
                "routing_cost_usd": 0.0, "calls": 0, "failed_calls": 0,
                "fallback_calls": 0,
            }
            latencies[group] = []
            under[group] = 0
        return row

    for rec in records:
        if rec.get("attempt", 0) == 0 and _key(rec) is not None:
            first[_key(rec)] = _entry(rec)
        group = group_of(rec)
        row = row_of(group)
        outcome = rec.get("outcome")
        row["attempts"] += 1
        if outcome == "ok":
            row["ok"] += 1
            latencies[group].append(float(rec.get("latency_ms", 0.0)))
        elif outcome == "error":
            row["errors"] += 1
        elif outcome == "invalid":
            row["invalid"] += 1
        row["input_tokens"] += int(rec.get("input_tokens", 0))
        row["output_tokens"] += int(rec.get("output_tokens", 0))
        row["cost_usd"] += float(rec.get("cost_usd", 0.0))
        row["routing_cost_usd"] += float(rec.get("routing_cost_usd", 0.0))
        if rec.get("final"):
            row["calls"] += 1
            if outcome != "ok":
                row["failed_calls"] += 1
            if _is_fallback(rec, first):
                row["fallback_calls"] += 1
            if outcome == "ok" and (rec.get("below_bar") is True
                                    or rec.get("below_bar_fallback") is True):
                under[group] += 1
    for rec in shadows:  # a group that only shadow records reach still has a row
        row_of(group_of(rec))
    for rec in flagged:  # v1.693: so does a group that only anomaly records reach
        row_of(group_of(rec))
    for rec in refused:  # v1.815: and one that only throttle records reach
        row_of(group_of(rec))
    for rec in cuts:  # v1.892: and one that only deadline records reach
        row_of(group_of(rec))
    rows = []
    for group, row in groups.items():
        row["cost_usd"] = round(row["cost_usd"], 6)
        row["routing_cost_usd"] = round(row["routing_cost_usd"], 6)
        row["fallback_rate"] = row["fallback_calls"] / row["calls"] if row["calls"] else 0.0
        values = sorted(latencies[group])
        row["p50_latency_ms"] = _nearest_rank(values, 0.50)
        row["p95_latency_ms"] = _nearest_rank(values, 0.95)
        row["below_bar_calls"] = under[group]
        rows.append(row)
    if audits is not None:
        _add_audit_keys(records, groups, group_of, audits)
    if cache:
        _add_cache_keys(records, groups, group_of)
    if shadow:
        _add_shadow_keys(shadows, groups, group_of)
    if anomalies:  # DESIGN 8.3 v1.693: the last key
        for row in groups.values():
            row["cache_miss_anomalies"] = 0
        for rec in flagged:
            groups[group_of(rec)]["cache_miss_anomalies"] += 1
    if rate_limited:  # DESIGN 8.3 v1.815: right before v1.729's three
        for row in groups.values():
            row["rate_limited_calls"] = 0
        for rec in refused:
            groups[group_of(rec)]["rate_limited_calls"] += 1
    if deadline_cut:  # DESIGN 8.3 v1.892: right after v1.815's key, before v1.729's three
        _add_deadline_cut_key(cuts, groups, group_of)
    if sides:  # DESIGN 8.3 v1.923: right after v1.892's key, before v1.729's three
        _add_side_keys(records, groups, group_of)
        if registry is not None:  # v1.925: right after v1.923's five, before v1.729's three
            _add_side_cost_keys(records, groups, group_of, registry)
    if registry is not None:  # DESIGN 8.3 v1.729: after every other key
        _add_current_price_keys(records, groups, group_of, registry)
    rows.sort(key=lambda r: (-r["cost_usd"], r["group"]))
    return rows


def _check_attempt(place: int, rec) -> None:
    """Refuse a mapping that lacks ``outcome`` as no attempt record, at its place among the records given (DESIGN 8.3
    v1.987, row REC14); from v1.988 (row REC14a) ``audited_results`` and ``shadow_pairs`` ask it too, of each record
    v1.598's filter keeps (DESIGN 8.3 v1.988). A record that is no mapping is left to the caller (row REC16)."""
    if isinstance(rec, Mapping) and "outcome" not in rec:   # DESIGN 8.3 v1.987: every attempt record holds it
        raise ValueError(f"record {place} (call_id {_shown(rec.get('call_id'))}): outcome is missing, so it is no "
                         "attempt record")


def _check_summed(place: int, rec: Mapping, keys: Tuple[Tuple[str, bool], ...] = _CHECKED) -> None:
    """Refuse a value of a key ``report`` sums that the executor never writes (DESIGN 8.3 v1.934, row REC1): each of
    ``keys`` (``_CHECKED`` unless given: ``attempt``, from v1.947 (row REC21), then ``_SUMMED``) the record holds,
    in 8.1's order, is an ``int`` that is not a ``bool``, at least 0, for a token count (``attempt`` among them), and
    a finite ``int`` or ``float`` that is not a ``bool``, at least 0, for a cost or a latency (``_finite_cost``); from
    v1.935 (row REC4) an ``int`` too large for a float is no finite number, refused by the same message.
    ``budget_report`` passes ``_SPENT`` (DESIGN 8.3 v1.938). From v1.987 (row REC14) a mapping that lacks
    ``outcome`` is refused first, as no attempt record (DESIGN 8.3 v1.987); a record that is no mapping is read
    as before (row REC16)."""
    _check_attempt(place, rec)
    for key, count in keys:
        if key not in rec:
            continue
        value = rec[key]
        if count and (not isinstance(value, int) or isinstance(value, bool) or value < 0):
            raise ValueError(f"record {place} (call_id {_shown(rec.get('call_id'))}): {key} must be an int >= 0, "
                             f"got {_shown(value)}")
        if count:
            continue
        if not _finite_cost(value):   # from v1.938 False for an int too large for a float (DESIGN 8.3 v1.935)
            raise ValueError(f"record {place} (call_id {_shown(rec.get('call_id'))}): {key} must be a finite number >= 0, "
                             f"got {_shown(value)}")


_PRICED = ("input_tokens", "output_tokens", "cached_input_tokens", "cache_write_tokens")  # the order 8.3 v1.936 names


def _check_priced(rec: Mapping, keys) -> None:
    """Refuse a count a price step passes to ``Model.cost`` that ``float()`` cannot convert, the first of ``keys`` in
    their order, before ``Model.cost`` is called, where it raised ``OverflowError`` (DESIGN 8.3 v1.936, row REC6); a
    value that is no ``int``, or a ``bool``, is left to ``Model.cost``'s own checks."""
    for key in keys:
        value = rec.get(key)
        if not isinstance(value, int) or isinstance(value, bool):
            continue
        try:
            float(value)
        except OverflowError:
            raise ValueError(f"call_id {_shown(rec.get('call_id'))}: {key} is too large for a float to price, "
                             f"got {_shown(value)}") from None


def _sum_costs(values: Iterable[float]) -> float:
    """``math.fsum`` of costs, or ``inf`` where it raises ``OverflowError``, as ``report``'s running ``cost_usd`` sum
    overflows to ``inf`` (DESIGN 8.3 v1.936, row REC6): each term is at least 0, finite or ``inf``, so the exact sum
    then rounds to the largest float or past it (DESIGN 8.3 v1.943, row REC17)."""
    try:
        return fsum(values)
    except OverflowError:
        return float("inf")


def _add_deadline_cut_key(cuts: List[dict], groups: Dict[str, dict], group_of) -> None:
    """Add v1.892's ``deadline_cut_calls`` to each row of ``groups``: the distinct ``call_id`` values of the
    group's deadline records, each read as ``_key`` reads one, so one that cannot be a dict key counts alone
    (DESIGN 8.3)."""
    seen: Dict[str, set] = {group: set() for group in groups}
    alone: Dict[str, int] = {group: 0 for group in groups}
    for rec in cuts:
        group, key = group_of(rec), _key(rec)
        if key is None:
            alone[group] += 1
        else:
            seen[group].add(key)
    for group, row in groups.items():
        row["deadline_cut_calls"] = len(seen[group]) + alone[group]


def _side_counts(rec: dict) -> Optional[List[int]]:
    """A side record's four counts, or None for any other record: all four side keys, each an ``int`` that is not a
    ``bool``, at least 0 (the test ``audited_results`` reads one by, DESIGN 8.3 v1.678 and v1.923)."""
    counts = [rec.get(key) for key in _SIDE_TOTALS]
    if all(isinstance(n, int) and not isinstance(n, bool) and n >= 0 for n in counts):
        return counts
    return None


def _add_side_keys(records: List[dict], groups: Dict[str, dict], group_of) -> None:
    """Add v1.923's five keys to each row of ``groups``: the group's side records and the sums of the four over them;
    any other record adds 0 (DESIGN 8.3)."""
    for row in groups.values():
        row["pair_attempts"] = 0
        row.update(dict.fromkeys(_SIDE_TOTALS, 0))
    for rec in records:
        counts = _side_counts(rec)
        if counts is not None:
            row = groups[group_of(rec)]
            row["pair_attempts"] += 1
            for key, n in zip(_SIDE_TOTALS, counts):
                row[key] += n


def _add_side_cost_keys(records: List[dict], groups: Dict[str, dict], group_of, registry: Registry) -> None:
    """Add v1.925's three keys to each row of ``groups``: each side's cost over the group's side records, its root and
    leaf the one split of the record's ``model`` into two registry IDs at a ``+`` (7 v1.685), and the side records
    with no such split, the costs None while the group has one (DESIGN 8.3)."""
    roots: Dict[str, List[float]] = {group: [] for group in groups}
    leaves: Dict[str, List[float]] = {group: [] for group in groups}
    unpriced: Dict[str, int] = {group: 0 for group in groups}
    for rec in records:
        counts = _side_counts(rec)
        if counts is None:
            continue
        group, model_id = group_of(rec), rec.get("model")
        splits = _pair_splits(registry, model_id) if isinstance(model_id, str) else []
        if len(splits) != 1:
            unpriced[group] += 1
            continue
        root, leaf = splits[0]
        _check_priced(rec, _SIDE_TOTALS)   # v1.936: before either side is priced
        roots[group].append(registry.get(root).cost(counts[0], counts[1]))
        leaves[group].append(registry.get(leaf).cost(counts[2], counts[3]))
    for group, row in groups.items():
        row["root_cost_usd"] = None if unpriced[group] else round(_sum_costs(roots[group]), 6)   # v1.936
        row["leaf_cost_usd"] = None if unpriced[group] else round(_sum_costs(leaves[group]), 6)
        row["unpriced_pair_attempts"] = unpriced[group]


def _add_current_price_keys(records: List[dict], groups: Dict[str, dict], group_of,
                            registry: Registry) -> None:
    """Add the three v1.729 keys to each row of ``groups``; a ``model`` that cannot be a dict key is one the registry
    lacks, tested before any lookup, as ``_key`` reads a ``call_id`` (DESIGN 8.3 v1.930)."""
    costs: Dict[str, List[float]] = {group: [] for group in groups}
    unpriced: Dict[str, List[str]] = {group: [] for group in groups}
    for rec in records:
        group, model_id = group_of(rec), rec.get("model")
        if not _can_be_key(model_id) or model_id not in registry:   # v1.930: never look up a JSON array or object
            unpriced[group].append(str(model_id))
            continue
        _check_priced(rec, _PRICED)   # v1.936: before Model.cost
        try:
            cost = registry.get(model_id).cost(
                int(rec.get("input_tokens", 0)), int(rec.get("output_tokens", 0)),
                cached_input_tokens=rec.get("cached_input_tokens", 0),
                cache_write_tokens=rec.get("cache_write_tokens", 0))
        except ValueError as exc:
            raise ValueError(f"call_id {_shown(rec.get('call_id'))}: {exc}") from None
        costs[group].append(cost)
    for group, row in groups.items():
        row["cost_at_current_prices_usd"] = None if unpriced[group] else round(_sum_costs(costs[group]), 6)  # v1.936
        row["unpriced_attempts"] = len(unpriced[group])
        row["unpriced_models"] = sorted(set(unpriced[group]))


def _add_audit_keys(records: List[dict], groups: Dict[str, dict], group_of,
                    audits: Mapping[str, bool]) -> None:
    """Add the four v1.569 keys to each row of ``groups`` (DESIGN 8.3)."""
    attempts: Dict[object, List[dict]] = {}
    finals: Dict[object, dict] = {}
    for rec in records:
        call_id = rec.get("call_id")
        attempts.setdefault(call_id, []).append(rec)
        if rec.get("final"):
            if call_id in finals:
                raise ValueError(f"call_id {_shown(call_id)} has more than one final record, "
                                 "so its audit cannot be joined")
            finals[call_id] = rec
    calls: Dict[str, List[object]] = {group: [] for group in groups}
    for call_id, rec in finals.items():
        calls[group_of(rec)].append(call_id)
    for group, row in groups.items():
        audited = [c for c in calls[group] if isinstance(c, str) and c in audits]
        correct = sum(1 for c in audited
                      if finals[c].get("outcome") == "ok" and audits[c] is True)
        charged = [rec for c in calls[group] for rec in attempts[c]]
        complete = len(audited) == row["calls"]
        cost = _sum_costs(float(rec.get("cost_usd", 0.0)) for rec in charged)   # v1.936
        counted = all("input_tokens" in rec and "output_tokens" in rec for rec in charged)
        tokens = sum(int(rec["input_tokens"]) + int(rec["output_tokens"])
                     for rec in charged) if counted else 0
        row["audited_calls"] = len(audited)
        row["correct_calls"] = correct
        row["cost_per_success_usd"] = (round(cost / correct, 6)
                                       if complete and correct else None)
        row["successes_per_100k_tokens"] = (round(correct * 100000 / tokens, 6)
                                            if complete and counted and tokens else None)


def _add_cache_keys(records: List[dict], groups: Dict[str, dict], group_of) -> None:
    """Add the three v1.590 keys to each row of ``groups`` (DESIGN 8.3)."""
    cached = {group: 0 for group in groups}
    counted = {group: 0 for group in groups}
    for rec in records:
        if "cached_input_tokens" not in rec:
            continue                      # unknown, so neither a hit nor a miss
        value, size = rec["cached_input_tokens"], int(rec.get("input_tokens", 0))
        if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= size:
            raise ValueError(f"call_id {_shown(rec.get('call_id'))}: cached_input_tokens must be an "
                             f"integer from 0 to its input_tokens ({_shown(size)}), got {_shown(value)}")
        group = group_of(rec)
        cached[group] += value
        counted[group] += size
    for group, row in groups.items():
        row["cached_input_tokens"] = cached[group]
        row["cache_counted_input_tokens"] = counted[group]
        row["cache_hit_rate"] = (round(cached[group] / counted[group], 6)
                                 if counted[group] else None)


def _add_shadow_keys(shadows: List[dict], groups: Dict[str, dict], group_of) -> None:
    """Add the three v1.611 keys to each row of ``groups``, from the shadow records (DESIGN 8.3)."""
    for row in groups.values():
        row.update(shadow_calls=0, shadow_failed_calls=0, shadow_cost_usd=0.0)
    for rec in shadows:
        row = groups[group_of(rec)]
        row["shadow_cost_usd"] += float(rec.get("cost_usd", 0.0))
        if rec.get("final") is True:  # a JSON true, as shadow_pairs reads it; calls reads truthiness
            row["shadow_calls"] += 1
            if rec.get("outcome") != "ok":
                row["shadow_failed_calls"] += 1
    for row in groups.values():
        row["shadow_cost_usd"] = round(row["shadow_cost_usd"], 6)


def _admitted(router: Router, task: str) -> Tuple[Optional[str], Optional[float]]:
    """The route ``select`` admits for ``task`` in ``cost_effective`` and its ``list_cost``, or
    ``(None, None)`` when none clears the bar (DESIGN 8.3 v1.646)."""
    try:
        decision = router.select(task, "cost_effective")
    except NoModelClearsBar:
        return None, None
    if decision.below_bar:   # a measured route under the bar, or one on a prior: not admitted
        return None, None
    chosen = next(c for c in decision.candidates if c.model_id == decision.primary)
    return decision.primary, round(chosen.list_cost, 6)


def opportunities(records: Iterable[dict], *, audits: Optional[Mapping[str, bool]] = None,
                  target_cost_per_call: Optional[float] = None,
                  router: Optional[Router] = None) -> List[dict]:
    """The savings report: one row per task from a log (DESIGN 8.3 v1.645, row OPP1a).

    Budget records and shadow records (``shadow`` JSON ``true``) are dropped; the routed rest are
    grouped by ``task`` as ``report(routed, by="task", audits=audits)`` groups them, whose
    ``calls``, ``cost_usd`` and, with ``audits``, ``cost_per_success_usd`` each row keeps, so a task
    that only shadow records reach has no row. ``days``
    counts the UTC dates from the task's earliest to its latest record ``ts``, both counted; a
    ``ts`` that cannot be read raises ``ValueError``. Each row gives ``calls_per_day``,
    ``spend_share``, ``cost_per_call_usd`` and ``cost_per_day_usd`` and, with
    ``target_cost_per_call``, ``saving_per_day_usd``: ``calls_per_day * max(0, cost_per_call_usd -
    target)``, what the task would cost less each day if a route at the target served every call
    and cleared the bar, a hypothetical, not a return on what such a route costs to build. Rows
    are sorted by descending saving (None last) when a target is given, then by descending
    ``cost_per_day_usd``, then ``task``.

    With a ``router`` (DESIGN 8.3 v1.646, row OPP1b) each row also gives ``route``, the primary of
    ``router.select(task, "cost_effective")`` when that decision is not below the bar, else None,
    and ``route_list_cost_usd``, its ``list_cost``; with a target too, ``items_to_admit``, last:
    ``max(items_needed(rate, bar, confidence), min_samples)`` of the task, ``rate`` its audited
    calls' correct share, None without audits, with no audited call or when no count clears. A
    task of the log that ``router.tasks`` lacks raises ``ValueError`` naming it.

    From v1.934 each routed record is checked as ``report`` checks it (DESIGN 8.3 v1.934), named by its place in
    ``records``, before any ``ts`` is read. From v1.935 that check refuses an ``int`` too large for a float too
    (DESIGN 8.3 v1.935).
    From v1.936 its total over the tasks totals ``inf`` past the largest float (DESIGN 8.3 v1.936).
    From v1.940 ``spend_share`` is None in every row when that total is ``inf``, as when it is 0 (DESIGN 8.3
    v1.940).
    """
    if target_cost_per_call is not None:
        value = None
        if isinstance(target_cost_per_call, (int, float)) and not isinstance(target_cost_per_call, bool):
            try:
                value = float(target_cost_per_call)
            except OverflowError:   # an int too large for a float (review iter-499 should-fix 1)
                value = None
        if value is None or not isfinite(value) or value < 0:
            raise ValueError("target_cost_per_call must be None or a finite number >= 0, "
                             f"got {_shown(target_cost_per_call)}")
        target_cost_per_call = value
    if router is not None and not isinstance(router, Router):   # DESIGN 8.3 v1.646
        raise ValueError(f"router must be None or a Router, got {type(router).__name__}")
    routed = []
    for place, rec in enumerate(records):  # DESIGN 8.3 v1.934: report's check, at the places of the records given
        if _logged_call(rec) and rec.get("shadow") is not True:
            _check_summed(place, rec)
            routed.append(rec)
    dates: Dict[str, List[object]] = {}
    for rec in routed:
        try:
            day = _instant(rec.get("ts")).date()
        except ValueError:
            raise ValueError(f"call_id {_shown(rec.get('call_id'))}: ts {_shown(rec.get('ts'))} is no ISO 8601 "
                             "timestamp, so its task's days cannot be counted") from None
        dates.setdefault(str(rec.get("task")), []).append(day)
    # each routed record passed v1.934's check above, so report's own check of them cannot raise (DESIGN 8.3
    # v1.935, review iter-873 nit 2)
    groups = report(routed, by="task", audits=audits)
    if router is not None:
        unknown = sorted(group["group"] for group in groups if group["group"] not in router.tasks)
        if unknown:
            raise ValueError(f"tasks {unknown} of the log are no tasks of the router, so their "
                             "routes cannot be read")
    total = _sum_costs(row["cost_usd"] for row in groups)   # DESIGN 8.3 v1.936: inf past the largest float
    shared = total > 0 and isfinite(total)   # DESIGN 8.3 v1.940: no share of a total of 0 or inf
    rows = []
    for group in groups:
        calls, cost = group["calls"], group["cost_usd"]
        days = (max(dates[group["group"]]) - min(dates[group["group"]])).days + 1
        per_call = cost / calls if calls else None
        row = {"task": group["group"], "calls": calls, "days": days,
               "calls_per_day": round(calls / days, 6), "cost_usd": cost,
               "spend_share": round(cost / total, 6) if shared else None,
               "cost_per_call_usd": None if per_call is None else round(per_call, 6),
               "cost_per_day_usd": round(cost / days, 6)}
        if audits is not None:
            row["cost_per_success_usd"] = group["cost_per_success_usd"]
        if router is not None:
            row["route"], row["route_list_cost_usd"] = _admitted(router, group["group"])
        if target_cost_per_call is not None:
            row["target_cost_per_call_usd"] = target_cost_per_call
            row["saving_per_day_usd"] = (None if per_call is None else
                                         round(calls / days * max(0.0, per_call - target_cost_per_call), 6))
        if router is not None and target_cost_per_call is not None:
            task = router.tasks[group["group"]]
            needed = None
            if audits is not None and group["audited_calls"]:
                rate = group["correct_calls"] / group["audited_calls"]
                needed = items_needed(rate, task.bar, task.confidence)
            row["items_to_admit"] = None if needed is None else max(needed, task.min_samples)
        rows.append(row)
    rows.sort(key=lambda r: (-r["cost_per_day_usd"], r["task"]))
    if target_cost_per_call is not None:   # a stable sort keeps the order above within a saving
        rows.sort(key=lambda r: (r["saving_per_day_usd"] is None, -(r["saving_per_day_usd"] or 0.0)))
    return rows


_MODES = ("inline", "delegate")  # the two modes of a mode record (8.1 v1.687)


def delegation_follow(records: Iterable[dict], *, tasks: Optional[Mapping[str, Task]] = None) -> List[dict]:
    """The under-delegation report (DESIGN 8.3 v1.688, row DEL2a): one row per task and parent of a log's
    mode records (8.1 v1.687), with the delegate and inline advice counted, the share of each the agent
    took, and the point-biserial correlation of handing off with the work's input size; with ``tasks``, a
    row whose task has a ``min_delegation_follow`` (4.2 v1.688) gains it and ``below_follow``.

    Measurement only: it routes nothing and reads no registry or stats. Every record without an
    ``advised_mode`` key is passed by.

    From v1.1111 (DESIGN 8.3) each key of ``tasks`` is its task's ``name``, as a ``Router`` asks (5.2 v1.1082),
    else a ``ValueError`` before any record is read, and the mapping's ``items()`` is read once, so each row's
    minimum comes from the pairs checked.
    """
    pairs = tuple(tasks.items()) if isinstance(tasks, Mapping) else None  # DESIGN 8.3 v1.1111: read once
    if tasks is not None and (pairs is None or not all(
            isinstance(name, str) and isinstance(task, Task) for name, task in pairs)):
        raise ValueError(f"tasks must be None or a mapping of str to Task, got {_shown(tasks)}")
    for key, task in pairs or ():  # DESIGN 8.3 v1.1111: each keyed by its task's name, as 5.2 v1.1082 asks
        if key != task.name:
            raise ValueError(f"tasks key {_shown(key)} is not its task's name {_shown(task.name)}")
    floors = None if pairs is None else dict(pairs)  # the checked pairs, read for each row's minimum
    groups: Dict[Tuple[str, str], List[Tuple[bool, bool, int]]] = {}
    for rec in records:
        if "advised_mode" not in rec:
            continue
        call_id = rec.get("call_id")
        task, parent = rec.get("task"), rec.get("parent")
        advised, actual, size = rec.get("advised_mode"), rec.get("actual_mode"), rec.get("work_input_tokens")
        if not isinstance(task, str) or not isinstance(parent, str):
            raise ValueError(f"mode record {_shown(call_id)}: task and parent must be strings, "
                             f"got {_shown(task)} and {_shown(parent)}")
        for key, value in (("advised_mode", advised), ("actual_mode", actual)):
            if not isinstance(value, str) or value not in _MODES:
                raise ValueError(f"mode record {_shown(call_id)}: {key} must be 'inline' or 'delegate', got {_shown(value)}")
        if isinstance(size, bool) or not isinstance(size, int) or size < 0:
            raise ValueError(f"mode record {_shown(call_id)}: work_input_tokens must be an int >= 0, got {_shown(size)}")
        groups.setdefault((task, parent), []).append((advised == "delegate", actual == "delegate", size))
    rows = []
    for task, parent in sorted(groups):
        entries = groups[(task, parent)]
        delegate = [took for advised, took, _ in entries if advised]
        inline = [not took for advised, took, _ in entries if not advised]
        followed = sum(delegate)
        row = {"task": task, "parent": parent, "records": len(entries),
               "delegate_advised": len(delegate), "delegate_followed": followed,
               "delegate_follow_share": _share(followed, len(delegate)),
               "inline_advised": len(inline), "inline_followed": sum(inline),
               "inline_follow_share": _share(sum(inline), len(inline)),
               "delegate_size_correlation": _point_biserial([(took, size) for _, took, size in entries])}
        least = floors[task].min_delegation_follow if floors is not None and task in floors else None
        if least is not None:
            row["min_delegation_follow"] = float(least)
            row["below_follow"] = followed / len(delegate) < least if delegate else None
        rows.append(row)
    return rows


def _share(part: int, whole: int) -> Optional[float]:
    """``part / whole`` rounded to 6 places, None at a whole of 0 (8.3 v1.688)."""
    return round(part / whole, 6) if whole else None


def _point_biserial(points: List[Tuple[bool, int]]) -> Optional[float]:
    """The Pearson correlation of x (1 for a hand-off taken, else 0) with y (the work's input size), from
    integer sums: its square is divided in integers, so a size too large for a float raises nothing
    (8.3 v1.688). None with fewer than two points or when x or y is the same on every point."""
    n = len(points)
    if n < 2:
        return None
    sx = sum(1 for took, _ in points if took)  # x is 0 or 1, so the sum of x squared is sx
    sy = sum(size for _, size in points)
    sxy = sum(size for took, size in points if took)
    syy = sum(size * size for _, size in points)
    spread_x, spread_y = n * sx - sx * sx, n * syy - sy * sy
    if spread_x == 0 or spread_y == 0:
        return None
    num = n * sxy - sx * sy
    size = sqrt(num * num / (spread_x * spread_y))  # int / int: no float of a size is ever made
    return round(size if num >= 0 else -size, 6)


def budget_report(records: Iterable[dict], budgets: Sequence[Budget]) -> List[dict]:
    """Each budget's spend in each window as a percent of its limit (DESIGN 8.3 v1.598).

    The spend is the ``math.fsum`` of ``cost_usd`` over the attempt records the budget applies
    to, a ``day`` or ``month`` budget's window read from each record's ``ts``; the counts are of
    the budget records (8.1 v1.598) with the budget's name, the row's window and that event.

    From v1.938 each attempt record's ``cost_usd`` is checked as ``report`` checks a cost (DESIGN 8.3 v1.934), named
    by its place in ``records``, before any ``ts`` is read (DESIGN 8.3 v1.938). It runs whatever the budgets, and the
    keys it never reads are not checked.

    From v1.941 a window's spend is ``inf`` where its costs sum past the largest float, ``budget_used_pct`` is
    stated where 100 times the spend passes it, and a record that is no mapping is refused by its place (DESIGN 8.3
    v1.941).
    """
    if not isinstance(budgets, (list, tuple)) or not all(isinstance(b, Budget) for b in budgets):
        raise ValueError(f"budgets must be a list or tuple of Budget, got {_shown(budgets)}")
    names = [budget.name for budget in budgets]
    if len(set(names)) != len(names):
        raise ValueError(f"budget names must be unique, got {names}")
    records = list(records)
    for place, rec in enumerate(records):   # DESIGN 8.3 v1.938: v1.934's check of cost_usd, before any ts is read
        if not isinstance(rec, Mapping):   # DESIGN 8.3 v1.941 (review iter-877 nit 3)
            raise ValueError(f"record {place} must be a mapping, got {_shown(rec)}")
        if _logged_call(rec):
            _check_summed(place, rec, _SPENT)
    rows = []
    for budget in budgets:
        spend: Dict[Optional[str], List[float]] = {None: []} if budget.window == "total" else {}
        counts: Dict[Optional[str], Dict[str, int]] = {}
        for rec in records:
            # DESIGN 8.3 v1.687 and v1.692, 8.1 v1.814 and v1.878: no spend, no event
            if "advised_mode" in rec or "anomaly" in rec or "throttle_event" in rec or "deadline_event" in rec:
                continue
            if "budget_event" in rec:
                label = rec.get("window")
                if rec.get("budget") != budget.name or (
                        label is not None if budget.window == "total" else not isinstance(label, str)):
                    continue
                if rec["budget_event"] in ("warn", "refused"):  # review iter-446 nit 5
                    counts.setdefault(label, {"warn": 0, "refused": 0})[rec["budget_event"]] += 1
                continue
            if not budget.applies(rec.get("task"), rec.get("tags") or {}):
                continue
            spend.setdefault(_window(budget, rec), []).append(float(rec.get("cost_usd", 0.0)))
        labels = [None] if budget.window == "total" else sorted(set(spend) | set(counts))
        for label in labels:
            total = _sum_costs(spend.get(label, ()))   # DESIGN 8.3 v1.941: inf past the largest float (v1.936)
            tally = counts.get(label, {"warn": 0, "refused": 0})
            rows.append({"budget": budget.name, "window": label, "mode": budget.mode,
                         "limit_usd": budget.limit_usd, "spent_usd": round(total, 6),
                         "budget_used_pct": round(_percent(total, budget.limit_usd), 6),
                         "warn_records": tally["warn"], "refused_records": tally["refused"]})
    return rows


def _percent(total: float, limit: float) -> float:
    """``100 * total / limit`` as through v1.940 where ``100 * total`` is finite, else ``total / limit * 100`` for a
    finite ``total``, so a percent a float holds is stated, and ``inf`` for an ``inf`` one (DESIGN 8.3 v1.941, row
    REC10). ``limit`` is finite and above 0 (4.6) and ``total`` is never NaN, so the percent is never NaN. The test
    of an ``inf`` ``total`` changes no result, since ``total / limit * 100`` is ``inf`` there too: it is kept so the
    code reads as the rule's three cases (DESIGN 8.3 v1.943, row REC17)."""
    scaled = 100 * total
    if isfinite(scaled) or not isfinite(total):
        return scaled / limit
    return total / limit * 100


def shadow_pairs(records: Iterable[dict], *, checked: bool = False,
                 audits: Optional[Mapping[str, bool]] = None) -> List[dict]:
    """One pair record per shadow that ran, in the order of its shadow records (DESIGN 8.3 v1.610).

    A shadow record is an attempt record whose ``shadow`` is true; its routed side is the
    ``final`` record whose ``call_id`` and ``pair_id`` are both its ``pair_id``. Each side's ``correct``
    comes from ``checked=True`` (``ok`` true, ``invalid`` false) or from ``audits`` by call ID
    (an ``invalid`` side false whatever its audit), never both, and is None on an ``error`` side
    or with neither. ``checked=True`` is the caller's word that every call ran with a
    ``validate``, checked against the records from v1.618: a pair whose routed final record or
    shadow record says ``checked: false`` is refused, while a record without the key, from an
    older log, is taken on that word (DESIGN 8.3 v1.618, review iter-461 should-fix 5); a
    ``checked`` key that is not a real bool is refused whatever the labels. Budget records
    are dropped first, so a shadow that was not sent or whose hold was refused has no pair.
    A bad argument, or a log the executor cannot write, raises ``ValueError`` before any pair
    is returned. From v1.988 (row REC14a) a record v1.598's filter keeps that holds no ``outcome`` is refused at its
    place, as ``report`` refuses it from v1.987 (DESIGN 8.3 v1.988). From v1.1118 (row SLICE4) a pair whose routed
    final record's ``slice`` is not None and not a slice name in the form ``is_slice_name`` takes, 4.2 v1.1115's, is
    refused naming the pair, after every v1.618 check (DESIGN 4.2 v1.1118), so ``pairs`` writes no pair file that
    ``pair_results`` refuses.
    """
    if type(checked) is not bool:
        raise ValueError(f"checked must be true or false, got {_shown(checked)}")
    if audits is not None:
        if not isinstance(audits, Mapping):
            raise ValueError(f"audits must be None or a mapping of call ID to true or false, "
                             f"got {type(audits).__name__}")
        for call_id, correct in audits.items():
            if not isinstance(call_id, str) or not call_id:
                raise ValueError(f"audits: a call ID must be a non-empty string, got {_shown(call_id)}")
            if type(correct) is not bool:
                raise ValueError(f"audits: the audit of {_shown(call_id)} must be true or false, "
                                 f"got {_shown(correct)}")
        if checked:
            raise ValueError("pass checked=True or audits, not both: their labels could disagree")
    records = list(records)
    for place, rec in enumerate(records):   # DESIGN 8.3 v1.988: v1.987's check, at the places of the records given
        if isinstance(rec, Mapping) and _logged_call(rec):
            _check_attempt(place, rec)
    records = [rec for rec in records if _logged_call(rec)]
    shadows: List[dict] = []
    seen = set()
    for rec in records:
        if rec.get("shadow") is not True:
            continue
        pair_id = rec.get("pair_id")
        if not isinstance(pair_id, str) or not pair_id:
            raise ValueError(f"a shadow record's pair_id must be a non-empty string, got {_shown(pair_id)}")
        call_id = rec.get("call_id")
        if not isinstance(call_id, str) or not call_id:  # review iter-461 should-fix 3
            raise ValueError(f"pair_id {_shown(pair_id)}: its shadow record's call_id must be a "
                             f"non-empty string, got {_shown(call_id)}")
        if pair_id in seen:
            raise ValueError(f"pair_id {_shown(pair_id)} has more than one shadow record")
        seen.add(pair_id)
        shadows.append(rec)
    finals: Dict[str, List[dict]] = {}
    for rec in records:
        pair_id = rec.get("pair_id")
        if rec.get("shadow") is not True and isinstance(pair_id, str) and pair_id in seen \
                and rec.get("call_id") == pair_id and rec.get("final") is True:
            finals.setdefault(pair_id, []).append(rec)
    for rec in shadows:
        count = len(finals.get(rec["pair_id"], ()))
        if count != 1:
            raise ValueError(f"pair_id {_shown(rec['pair_id'])}: its routed call has "
                             f"{'no' if count == 0 else count} final records, so it is no pair")
    for rec in shadows:  # DESIGN 8.3 v1.618: what the records say about the check
        for side, record in (("routed", finals[rec["pair_id"]][0]), ("shadow", rec)):
            if "checked" not in record:
                continue  # a record from before v1.618: the caller's word, as in v1.610
            value = record["checked"]
            if type(value) is not bool:
                raise ValueError(f"pair_id {_shown(rec['pair_id'])}: its {side} record's checked must "
                                 f"be true or false, got {_shown(value)}")
            if checked and not value:
                raise ValueError(f"pair_id {_shown(rec['pair_id'])}: its {side} record says checked "
                                 f"false: its call ran no acceptance check (validate), so "
                                 f"checked=True (--checked) cannot label it; label it by "
                                 f"audits or leave it unlabelled")
    for rec in shadows:  # DESIGN 4.2 v1.1118: the routed final record's slice, in 4.2 v1.1115's form
        name = finals[rec["pair_id"]][0].get("slice")
        if name is not None and not is_slice_name(name):
            raise ValueError(f"pair_id {_shown(rec['pair_id'])}: its routed record's slice must be null or a non-empty "
                             f"string without '@' and with no white space at either end, got {_shown_slice(name)}")

    def correct(side: dict) -> Optional[bool]:
        outcome = side.get("outcome")
        if outcome == "error":
            return None                   # no answer, so never a wrong one
        if checked:
            return {"ok": True, "invalid": False}.get(outcome)
        if audits is not None:  # review iter-461 should-fix 2: the check rejected it
            return False if outcome == "invalid" else audits.get(side.get("call_id"))
        return None

    result = []
    for rec in shadows:
        routed = finals[rec["pair_id"]][0]
        result.append({"pair_id": rec["pair_id"], "task": routed.get("task"),
                       "slice": routed.get("slice"), "routed_route": _entry(routed),
                       "shadow_route": rec.get("model"), "shadow_call_id": rec.get("call_id"),
                       "shadow_outcome": rec.get("outcome"), "routed_correct": correct(routed),
                       "shadow_correct": correct(rec)})
    return result


def pair_results(pairs: Iterable[dict], *, records: Optional[Iterable[dict]] = None,
                 routes: Optional[Sequence[str]] = None) -> List[dict]:
    """The labeled results rows of a pair file, two per pair with both sides labelled (DESIGN 8.3 v1.613).

    Each such pair gives ``{"task", "model", "item", "correct"}`` for its routed route, then for its
    shadow route, the item its ``pair_id``, with ``slice`` last when the pair's is not None, so
    ``calibrate_from_results`` and ``item_outcomes`` read them; a pair with a None side adds no
    row. Every pair is checked before any row is returned, and a bad one raises ``ValueError``
    naming its 1-based position; a cascade or procedure route is refused, since its row would
    need ``escalated`` or ``cost_usd``, which a pair does not hold.

    v1.614: with ``records``, the monitor log the pairs came from, each row gains ``cost_usd``
    right after ``correct``, its side's final record's alone (a fallback's row is not charged for
    the failed attempt before it); with ``routes``, ``(routed, shadow)``, only that route pair's
    pairs give rows, so ``evaluate`` (DESIGN 12.3) reads them as a complete outcome matrix.

    v1.621: with ``records``, a routed side that is a cascade or a procedure gives its row too, at
    the summed cost of its route entry's records, a cascade's row with ``escalated`` after
    ``cost_usd``; a cascade or procedure ``shadow_route`` is still refused (DESIGN 8.3 v1.621).
    """
    if routes is not None and (not isinstance(routes, (list, tuple)) or len(routes) != 2
                               or not all(isinstance(r, str) and r for r in routes)
                               or routes[0] == routes[1]):
        raise ValueError(f"routes must be None or a list or tuple of two different non-empty "
                         f"strings, got {_shown(routes)}")
    if records is not None:
        records = list(records)
        for position, rec in enumerate(records, start=1):
            if not isinstance(rec, Mapping):
                raise ValueError(f"record {position} must be a mapping, got {_shown(rec)}")
    pairs = list(pairs)
    seen: Dict[str, int] = {}
    for position, item in enumerate(pairs, start=1):
        where = f"pair {position}"
        if not isinstance(item, Mapping):
            raise ValueError(f"{where} must be a mapping, got {_shown(item)}")
        for key in ("pair_id", "task", "routed_route", "shadow_route"):
            value = item.get(key)
            if not isinstance(value, str) or not value:
                raise ValueError(f"{where}: {key} must be a non-empty string, got {_shown(value)}")
        name = item.get("slice")
        if name is not None and not is_slice_name(name):  # DESIGN 4.2 v1.1117: 4.2 v1.1115's form
            raise ValueError(f"{where}: slice must be null or a non-empty string without '@' and with no white "
                             f"space at either end, got {_shown_slice(name)}")
        if name is not None and "@" in item["task"]:  # review iter-464 must-fix 1 (4.3 v1.511)
            raise ValueError(f"{where}: a sliced pair's task must hold no '@', got {_shown(item['task'])}")
        for key in ("routed_correct", "shadow_correct"):
            if item.get(key) is not None and type(item.get(key)) is not bool:
                raise ValueError(f"{where}: {key} must be true, false or null, got {_shown(item.get(key))}")
        if item["routed_route"] == item["shadow_route"]:
            raise ValueError(f"{where}: routed_route and shadow_route are both "
                             f"{_shown(item['routed_route'])}, so it compares no two routes")
        for key in ("routed_route", "shadow_route"):
            if _entry_kind(item[key]) is None:
                continue
            if records is None:
                raise ValueError(f"{where}: {key} {_shown(item[key])} is a cascade's or a procedure's, "
                                 "whose row needs escalated or cost_usd, which a pair does not hold")
            if key == "shadow_route":  # DESIGN 8.3 v1.621: 4.2 v1.607 shadows on a registry model
                raise ValueError(f"{where}: {key} {_shown(item[key])} is a cascade's or a procedure's, "
                                 "which the executor never shadows on, since it shadows on a "
                                 "registry model only, so the pair is not of a monitor log")
        if item["pair_id"] in seen:
            raise ValueError(f"{where}: pair_id {_shown(item['pair_id'])} is also pair "
                             f"{seen[item['pair_id']]}'s")
        seen[item["pair_id"]] = position
    kept = [(position, item) for position, item in enumerate(pairs, start=1)
            if item.get("routed_correct") is not None and item.get("shadow_correct") is not None
            and (routes is None or (item["routed_route"], item["shadow_route"]) == tuple(routes))]
    costs = None if records is None else _pair_costs(kept, records)
    rows = []
    for position, item in kept:
        for side, route, correct in (("routed", "routed_route", "routed_correct"),
                                     ("shadow", "shadow_route", "shadow_correct")):
            out = {"task": item["task"], "model": item[route], "item": item["pair_id"],
                   "correct": item[correct]}
            if costs is not None:
                out["cost_usd"] = costs[position, side]
                if side == "routed" and (position, "escalated") in costs:  # DESIGN 8.3 v1.621
                    out["escalated"] = costs[position, "escalated"]
            if item.get("slice") is not None:
                out["slice"] = item["slice"]
            rows.append(out)
    return rows


def audited_results(records: Iterable[dict], audits: Mapping[str, bool], *,
                    since: Optional[str] = None, until: Optional[str] = None) -> List[dict]:
    """The labeled results rows of a monitor log's audited calls (DESIGN 8.3 v1.632, row M1a).

    Budget records are dropped first. Each record of an audited call that holds an answer gives
    ``{"task", "model", "item", "correct"}``, the item its call ID, then the record's
    ``input_tokens`` and ``output_tokens`` when both are counts, and ``slice`` last when not None:
    the final ``ok`` record labelled by its audit, and each ``invalid`` record ``false``, since
    the task's check rejected it; an ``error`` record gives no row. With ``since`` or ``until``,
    ISO 8601 timestamps (no offset reads as UTC), only the calls whose final record's ``ts`` is in
    ``[since, until)`` give rows, so ``calibrate_from_results`` keeps a recent window's stats apart
    from the all-time file. Every audited call is checked before any row is returned, and a bad
    input raises ``ValueError``. From v1.1166 (row CALTOK1) a record whose token counts or side totals it copies
    into its row is refused at its place when one is above ``2**53`` (DESIGN 4.3 v1.1166).

    v1.636 (row M1d): a cascade's or a procedure's route entry gives one row, its answer's: a
    cascade's ``model`` its ``cascade`` with ``escalated`` and no token counts, a procedure's its
    closing record's ``model`` with ``cost_usd``, the ``math.fsum`` of the entry's records; a
    handed-up cheap leg and a procedure's model calls give none (DESIGN 8.3 v1.636).

    v1.637 (row LAT2): each row carries ``latency_ms`` before ``slice``, its route entry's time to
    its answer: a plain record's, a cascade's legs' ``math.fsum``, a procedure's closing record's
    alone, which times its run; none when a value is not a finite number >= 0 (DESIGN 8.3 v1.637).

    From v1.938 it keeps its own reading of a record's token counts, time and cost, not ``report``'s check, and
    reads an ``int`` too large for a float as no finite number (DESIGN 8.3 v1.938). From v1.988 (row REC14a) a record
    v1.598's filter keeps that holds no ``outcome`` is refused at its place, as ``report`` refuses it from v1.987
    (DESIGN 8.3 v1.988).
    That place counts the records given from 0, as ``report``'s does, while the check of a record that is no
    mapping, made first, counts them from 1 (DESIGN 8.3 v1.989, row DOC108).
    """
    records = list(records)
    for position, rec in enumerate(records, start=1):
        if not isinstance(rec, Mapping):
            raise ValueError(f"record {position} must be a mapping, got {_shown(rec)}")
    if not isinstance(audits, Mapping) or not all(
            isinstance(call_id, str) and call_id and type(correct) is bool
            for call_id, correct in audits.items()):
        raise ValueError("audits must be a mapping of call ID to true or false, "
                         f"got {_shown(audits)}")
    bounds = []
    for name, value in (("since", since), ("until", until)):
        try:
            bounds.append(None if value is None else _instant(value))
        except ValueError:
            raise ValueError(f"{name} must be None or an ISO 8601 timestamp str, "
                             f"got {_shown(value)}") from None
    start, end = bounds
    if start is not None and end is not None and not start < end:
        raise ValueError(f"since must be before until, got since={_shown(since)} and until={_shown(until)}")
    for place, rec in enumerate(records):   # DESIGN 8.3 v1.988: v1.987's check, at the places of the records given
        if _logged_call(rec):
            _check_attempt(place, rec)
    calls: Dict[str, List[Mapping]] = {}
    places: Dict[str, List[int]] = {}   # DESIGN 4.3 v1.1166: each record's place, for _audited_row's refusal
    for place, rec in enumerate(records):
        call_id = rec.get("call_id")
        if _logged_call(rec) and isinstance(call_id, str) and call_id in audits:
            calls.setdefault(call_id, []).append(rec)
            places.setdefault(call_id, []).append(place)
    rows: List[dict] = []
    for call_id, recs in calls.items():
        finals = [rec for rec in recs if rec.get("final") is True]
        if len(finals) != 1:
            raise ValueError(f"call_id {_shown(call_id)} has {'no' if not finals else 'more than one'} "
                             "final record, so its audit cannot be joined")
        final = finals[0]
        kept = True
        if start is not None or end is not None:
            try:
                stamp = _instant(final.get("ts"))
            except ValueError:
                raise ValueError(f"call_id {_shown(call_id)}: ts {_shown(final.get('ts'))} is no ISO 8601 "
                                 "timestamp, so the window cannot read it") from None
            kept = (start is None or start <= stamp) and (end is None or stamp < end)
        for place, rec in zip(places[call_id], recs):
            if "procedure" in rec and "model_calls" not in rec:
                continue                  # DESIGN 8.3 v1.636: a model call of a procedure's run
            if rec.get("outcome") == "invalid":
                correct = False
            elif rec.get("final") is True and rec.get("outcome") == "ok":   # the one final record
                correct = audits[call_id]
            else:
                continue                  # an error, or no answer of this call
            out = _audited_row(call_id, rec, correct, recs, place)
            if kept:
                rows.append(out)
    return rows


def _audited_row(call_id: str, rec: Mapping, correct: bool, recs: List[Mapping], place: int) -> dict:
    """One row of ``audited_results``, its record's fields checked (DESIGN 8.3 v1.632); a
    cascade's or a procedure's entry checked as ``pair_results`` checks one (v1.636). From v1.1166 each count it
    copies is at most ``2**53``, or the record is refused at ``place`` by ``_check_ceiling`` (DESIGN 4.3 v1.1166)."""
    kind = "cascade" if "cascade" in rec else "procedure" if "procedure" in rec else None
    for key in ("task", "cascade" if kind == "cascade" else "model"):
        value = rec.get(key)
        if not isinstance(value, str) or not value:
            raise ValueError(f"call_id {_shown(call_id)}: {key} must be a non-empty string, got {_shown(value)}")
    name = rec.get("slice")
    if name is not None and not is_slice_name(name):  # DESIGN 4.2 v1.1117: 4.2 v1.1115's form, whatever the window
        raise ValueError(f"call_id {_shown(call_id)}: slice must be null or a non-empty string "
                         f"without '@' and with no white space at either end, got {_shown_slice(name)}")
    if name is not None and "@" in rec["task"]:   # DESIGN 4.3 v1.511
        raise ValueError(f"call_id {_shown(call_id)}: a sliced call's task must hold no '@', "
                         f"got {_shown(rec['task'])}")
    model = rec["cascade"] if kind == "cascade" else rec["model"]
    out = {"task": rec["task"], "model": model, "item": call_id, "correct": correct}
    times = [rec.get("latency_ms")]       # DESIGN 8.3 v1.637: a procedure's times its whole run
    if kind == "cascade":
        out["escalated"] = _audited_cascade(call_id, rec, model, recs)
        times = [other.get("latency_ms") for other in recs if _entry(other) == model]  # its legs
    elif kind == "procedure":
        out["cost_usd"] = _audited_procedure(call_id, rec, model, recs)
    else:
        sizes = (rec.get("input_tokens"), rec.get("output_tokens"))
        if all(isinstance(n, int) and not isinstance(n, bool) and n >= 0 for n in sizes):
            _check_ceiling(place, call_id, rec, ("input_tokens", "output_tokens"))   # DESIGN 4.3 v1.1166
            out["input_tokens"], out["output_tokens"] = sizes
        sides = [rec.get(key) for key in _SIDE_TOTALS]  # DESIGN 8.3 v1.678: a pair's four, or none
        if all(isinstance(n, int) and not isinstance(n, bool) and n >= 0 for n in sides):
            _check_ceiling(place, call_id, rec, _SIDE_TOTALS)   # DESIGN 4.3 v1.1166: after the token counts
            out.update(zip(_SIDE_TOTALS, sides))
    if all(_finite_cost(value) for value in times):
        try:
            total = fsum(times)
        except OverflowError:
            total = float("inf")
        if isfinite(total):
            out["latency_ms"] = total
    if name is not None:
        out["slice"] = name
    return out


def _check_ceiling(place: int, call_id: str, rec: Mapping, keys: Sequence[str]) -> None:
    """Refuse a record whose count at one of ``keys``, each an int >= 0, is above ``2**53`` (``_MAX_TOKENS``), the
    first in ``keys``' order, at its place among the records given: one call's count, which ``calibrate_from_results``
    reads as one token or side trial's, held to v1.1164's and v1.1165's ceiling (DESIGN 4.3 v1.1166)."""
    for key in keys:
        if operator.index(rec[key]) > _MAX_TOKENS:
            raise ValueError(f"record {place} (call_id {_shown(call_id)}): {key} must be at most 2**53, "
                             f"got {_shown(rec[key])}")


def _audited_cascade(call_id: str, rec: Mapping, model: str, recs: List[Mapping]) -> bool:
    """A cascade row's ``escalated``, its entry checked as v1.621 checks one (DESIGN 8.3 v1.636)."""
    if ">" not in model or model.startswith("proc:"):
        raise ValueError(f"call_id {_shown(call_id)}: cascade must be a cascade's route ID, holding '>' "
                         f"and not starting with 'proc:', got {_shown(model)}")
    escalated = rec.get("escalated")
    if type(escalated) is not bool:
        raise ValueError(f"call_id {_shown(call_id)}: its cascade record's escalated must be true or "
                         f"false, got {_shown(escalated)}")
    legs = [other for other in recs if _entry(other) == model]
    if not escalated and len(legs) != 1:
        raise ValueError(f"call_id {_shown(call_id)}: its cascade {_shown(model)} kept its cheap answer, so its "
                         "route entry needs that record alone, and the call holds "
                         f"{len(legs)} records of it")
    if escalated and (len(legs) != 2 or legs[1] is not rec or legs[0].get("escalated") is not True
                      or legs[0].get("final") is True):
        raise ValueError(f"call_id {_shown(call_id)}: its cascade {_shown(model)} handed up, so its route entry "
                         "needs its cheap leg's record (escalated true, final not true) before this "
                         f"one, and the call holds {len(legs)} record{'' if len(legs) == 1 else 's'} "
                         "of it")
    return escalated


def _audited_procedure(call_id: str, rec: Mapping, model: str, recs: List[Mapping]) -> float:
    """A procedure row's ``cost_usd``, the ``math.fsum`` of its entry's records, checked as v1.621
    checks them (DESIGN 8.3 v1.636)."""
    if not model.startswith("proc:"):
        raise ValueError(f"call_id {_shown(call_id)}: a procedure's closing record's model must be its "
                         f"route ID, starting with 'proc:', got {_shown(model)}")
    count = rec.get("model_calls")
    if type(count) is not int or count < 0:
        raise ValueError(f"call_id {_shown(call_id)}: its procedure's closing record's model_calls must be "
                         f"an integer >= 0, got {_shown(count)}")
    legs = [other for other in recs if _entry(other) == model]
    earlier = [other for other in legs if other is not rec]
    if len(earlier) != count:
        raise ValueError(f"call_id {_shown(call_id)}: its procedure {_shown(model)} made {_shown(count)} model "
                         f"call{'' if count == 1 else 's'}, and the call holds {len(earlier)} "
                         f"record{'' if len(earlier) == 1 else 's'} of them")
    if not _finite_cost(rec.get("cost_usd")):
        raise ValueError(f"call_id {_shown(call_id)}: its procedure's closing record's cost_usd must be a "
                         f"finite number >= 0, got {_shown(rec.get('cost_usd'))}")
    for other in earlier:
        if not _finite_cost(other.get("cost_usd")):
            raise ValueError(f"call_id {_shown(call_id)}: a record of its procedure {_shown(model)} before its "
                             f"closing one has cost_usd {_shown(other.get('cost_usd'))}, not a finite "
                             "number >= 0")
    try:
        total = fsum(other["cost_usd"] for other in legs)
    except OverflowError:
        total = float("inf")
    if not isfinite(total):
        raise ValueError(f"call_id {_shown(call_id)}: the costs of its procedure {_shown(model)} sum past the "
                         "largest float")
    return total


def _finite_cost(value: object) -> bool:
    """A finite number >= 0, never a bool, as 12.1 reads a cost (DESIGN 8.3 v1.614); from v1.938 (row REC2) an
    ``int`` too large for a float is none, as v1.935 reads finite, where ``isfinite`` raised ``OverflowError``."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return isfinite(value) and value >= 0
    except OverflowError:   # DESIGN 8.3 v1.938, review iter-874 nit 4
        return False


FELL_BELOW, ROSE_ABOVE = "fell_below", "rose_above"   # DESIGN 8.3 v1.633
WENT_OVER, CAME_UNDER = "went_over", "came_under"     # DESIGN 8.3 v1.638


def drift_check(all_time: Stats, window: Stats, tasks: Mapping[str, Task]) -> List[dict]:
    """Judge each (task, route) key of two ``Stats`` against its task's bar (DESIGN 8.3 v1.633, row M1b).

    ``all_time`` is the stats a route is admitted on and ``window`` a recent window's, as
    ``calibrate_from_results(audited_results(..., since=...))`` gives them; ``tasks`` maps a task
    name to its ``Task``. One row per key of either, sorted, a key held by one alone read as 0 of 0
    in the other: ``task``, ``route``, both sides' successes, trials and Wilson lower bound at the
    task's confidence, then ``bar``, ``min_samples``, ``confidence`` and ``flag``. A side clears the
    bar when it holds at least ``min_samples`` trials and its bound is at or above ``bar``, as
    ``select`` admits a measured route; ``flag`` is ``"fell_below"`` when the all-time side clears
    and the window, with at least ``min_samples`` trials, does not, ``"rose_above"`` when the
    all-time side does not and the window does, else None. A ``<task>@<slice>`` key takes the
    slice's ``bar`` and ``min_samples`` where the task gives them, and a key of no task given has no
    row. A bad input raises ``ValueError`` before any row is returned.

    From v1.638 (row LAT3) a row whose task sets ``max_p95_ms`` adds ``all_time_p95_ms`` and
    ``window_p95_ms``, each side's p95 as rule 5e reads it (None under ``min_samples`` times), then
    ``max_p95_ms``, ``latency_unknown`` and ``latency_flag``: ``"went_over"`` when the all-time side
    is on time (its p95 at or under the bar, or none under ``"allow"``) and the window's p95 is over
    the bar, ``"came_under"`` when the all-time side is not on time and the window's p95 is at or
    under it, else None.
    """
    for name, value in (("all_time", all_time), ("window", window)):
        if not isinstance(value, Stats):
            raise ValueError(f"{name} must be a Stats, got {type(value).__name__}")
    if not isinstance(tasks, Mapping):
        raise ValueError(f"tasks must be a mapping of task name to Task, got {type(tasks).__name__}")
    for key, task in tasks.items():
        if not isinstance(task, Task):
            raise ValueError(f"tasks[{_shown(key)}] must be a Task, got {type(task).__name__}")
        if key != task.name:
            raise ValueError(f"tasks key {_shown(key)} is not its task's name {_shown(task.name)}")
    keys = sorted({key for key, _ in all_time.items()} | {key for key, _ in window.items()})
    rows: List[dict] = []
    for task_key, route in keys:
        judged = _drift_bar(task_key, tasks)
        if judged is None:
            continue                      # a key of no task given
        bar, min_samples, confidence, task = judged
        sides = []
        for stats in (all_time, window):
            successes, trials = stats.get(task_key, route)
            bound = wilson_lower_bound(successes, trials, confidence)
            sides.append((successes, trials, bound, trials >= min_samples and bound >= bar))
        (s_all, t_all, lb_all, clears_all), (s_win, t_win, lb_win, clears_win) = sides
        flag = None
        if t_win >= min_samples and clears_all != clears_win:
            flag = FELL_BELOW if clears_all else ROSE_ABOVE
        rows.append({"task": task_key, "route": route,
                     "all_time_successes": s_all, "all_time_trials": t_all, "all_time_lb": lb_all,
                     "window_successes": s_win, "window_trials": t_win, "window_lb": lb_win,
                     "bar": bar, "min_samples": min_samples, "confidence": confidence, "flag": flag})
        if task.max_p95_ms is not None:   # DESIGN 8.3 v1.638
            rows[-1].update(_drift_latency(task, task_key, route, min_samples, all_time, window))
    return rows


def _drift_latency(task: Task, task_key: str, route: str, min_samples: int,
                   all_time: Stats, window: Stats) -> dict:
    """A timed row's latency keys (DESIGN 8.3 v1.638): each side's p95 as rule 5e reads it, the
    bar, ``latency_unknown`` and ``latency_flag``."""
    p95s = [stats.p95_latency_ms(task_key, route)
            if len(stats.latencies(task_key, route)) >= min_samples else None
            for stats in (all_time, window)]
    p95_all, p95_win = p95s
    bar = task.max_p95_ms
    on_time_all = p95_all <= bar if p95_all is not None else task.latency_unknown == "allow"
    latency_flag = None
    if p95_win is not None and on_time_all != (p95_win <= bar):
        latency_flag = WENT_OVER if on_time_all else CAME_UNDER
    return {"all_time_p95_ms": p95_all, "window_p95_ms": p95_win, "max_p95_ms": bar,
            "latency_unknown": task.latency_unknown, "latency_flag": latency_flag}


def _drift_bar(task_key: str, tasks: Mapping[str, Task]) -> Optional[Tuple[float, int, float, Task]]:
    """``(bar, min_samples, confidence, task)`` of a stats key's task, a slice's own bar and
    ``min_samples`` where its task gives them (DESIGN 5.2 v1.511, 8.3 v1.633), or None for a key of
    no task given; ``task`` is the one whose time bar the row reads (v1.638)."""
    if task_key in tasks:
        task = tasks[task_key]
        return task.bar, task.min_samples, task.confidence, task
    if task_key.count("@") != 1:
        return None
    base, name = task_key.split("@")
    if base not in tasks or not name:
        return None
    task = tasks[base]
    own = task.slices.get(name, {})
    return own.get("bar", task.bar), own.get("min_samples", task.min_samples), task.confidence, task


def _entry_kind(route: str) -> Optional[str]:
    """``"procedure"`` for a ``proc:`` route, ``"cascade"`` for any other holding ``>``, else None,
    as stats keys are read (DESIGN 4.3 v1.577, 8.3 v1.621)."""
    if route.startswith("proc:"):
        return "procedure"
    return "cascade" if ">" in route else None


def _pair_costs(kept: List[tuple], records: List[Mapping]) -> Dict[tuple, object]:
    """Each kept pair's side costs, ``{(position, side): cost_usd}``, read from the final record of
    its routed call and of its shadow call in the log (DESIGN 8.3 v1.614); a cascade's or a
    procedure's routed side sums its route entry's records, and a cascade's adds
    ``(position, "escalated")`` (v1.621). From v1.1175 each cost is read by ``_finite_cost`` and a refused one
    shown by ``_shown`` (DESIGN 8.3 v1.1175)."""
    records = [rec for rec in records if _logged_call(rec)]
    routed: Dict[str, List[Mapping]] = {}
    shadow: Dict[tuple, List[Mapping]] = {}
    calls: Dict[str, List[Mapping]] = {}  # v1.621: every record of each routed call, in log order
    for rec in records:
        call_id, pair_id = rec.get("call_id"), rec.get("pair_id")
        if not isinstance(call_id, str) or not isinstance(pair_id, str):
            continue
        if rec.get("shadow") is not True and call_id == pair_id:
            calls.setdefault(pair_id, []).append(rec)
        if rec.get("final") is not True:
            continue
        if rec.get("shadow") is True:
            shadow.setdefault((pair_id, call_id), []).append(rec)
        elif call_id == pair_id:
            routed.setdefault(pair_id, []).append(rec)
    costs: Dict[tuple, object] = {}
    for position, item in kept:
        where, pair_id = f"pair {position}", item["pair_id"]
        found = routed.get(pair_id, [])
        if len(found) != 1:
            raise ValueError(f"{where}: its routed call {_shown(pair_id)} has "
                             f"{'no' if not found else len(found)} final record"
                             f"{'s' if len(found) > 1 else ''} in the log")
        routed_rec = found[0]
        call_id = item.get("shadow_call_id")
        if not isinstance(call_id, str) or not call_id:
            raise ValueError(f"{where}: shadow_call_id must be a non-empty string, got {_shown(call_id)}")
        found = shadow.get((pair_id, call_id), [])
        if len(found) != 1:
            raise ValueError(f"{where}: its shadow call {_shown(call_id)} has "
                             f"{'no' if not found else len(found)} final record"
                             f"{'s' if len(found) > 1 else ''} in the log")
        shadow_rec = found[0]
        if _entry(routed_rec) != item["routed_route"]:  # the pair is not of this log
            raise ValueError(f"{where}: the log's routed call {_shown(pair_id)} ends on "
                             f"{_shown(_entry(routed_rec))}, not on its routed_route "
                             f"{_shown(item['routed_route'])}")
        if shadow_rec.get("model") != item["shadow_route"]:
            raise ValueError(f"{where}: the log's shadow call {_shown(call_id)} ran "
                             f"{_shown(shadow_rec.get('model'))}, not its shadow_route "
                             f"{_shown(item['shadow_route'])}")
        route = item["routed_route"]
        kind = _entry_kind(route)
        legs = [rec for rec in calls.get(pair_id, []) if _entry(rec) == route]
        earlier = [rec for rec in legs if rec is not routed_rec]
        if kind == "cascade":  # DESIGN 8.3 v1.621: the cheap leg, then the strong one if handed up
            escalated = routed_rec.get("escalated")
            if type(escalated) is not bool:
                raise ValueError(f"{where}: its routed cascade's final record's escalated must "
                                 f"be true or false, got {_shown(escalated)}")
            if escalated and (len(earlier) != 1 or earlier[0].get("escalated") is not True
                              or earlier[0].get("final") is True):
                raise ValueError(f"{where}: its routed cascade {_shown(route)} handed up, so its route "
                                 "entry needs its cheap leg's record (escalated true, final not "
                                 "true) and its final record, and the log holds "
                                 f"{len(legs)} record{'' if len(legs) == 1 else 's'} of it")
            if not escalated and earlier:
                raise ValueError(f"{where}: its routed cascade {_shown(route)} kept its cheap answer, so "
                                 "its route entry needs its final record alone, and the log holds "
                                 f"{len(legs)} records of it")
            costs[position, "escalated"] = escalated
        elif kind == "procedure":  # its model calls, then the closing record
            count = routed_rec.get("model_calls")
            if type(count) is not int or count < 0:
                raise ValueError(f"{where}: its routed procedure's closing record's model_calls "
                                 f"must be an integer >= 0, got {_shown(count)}")
            if len(earlier) != count:
                raise ValueError(f"{where}: its routed procedure {_shown(route)} made {_shown(count)} model "
                                 f"call{'' if count == 1 else 's'}, and the log holds "
                                 f"{len(earlier)} record{'' if len(earlier) == 1 else 's'} of them")
        for side, rec in (("routed", routed_rec), ("shadow", shadow_rec)):
            cost = rec.get("cost_usd")
            if not _finite_cost(cost):  # DESIGN 8.3 v1.1175: an int too large for a float is none
                raise ValueError(f"{where}: the {side} final record's cost_usd must be a finite "
                                 f"number >= 0, got {_shown(cost)}")
            costs[position, side] = cost
        if kind is not None:
            for rec in earlier:
                cost = rec.get("cost_usd")
                if not _finite_cost(cost):  # DESIGN 8.3 v1.1175
                    raise ValueError(f"{where}: a record of its routed entry {_shown(route)} before its "
                                     f"final one has cost_usd {_shown(cost)}, not a finite number >= 0")
            try:
                total = fsum(rec["cost_usd"] for rec in legs)
            except OverflowError:
                total = float("inf")
            if not isfinite(total):
                raise ValueError(f"{where}: the costs of its routed entry {_shown(route)} sum past the "
                                 "largest float")
            costs[position, "routed"] = total
    return costs


def _window(budget: Budget, rec: dict) -> Optional[str]:
    """The label of ``budget``'s window that holds the record's ``ts``, None for ``total``."""
    if budget.window == "total":
        return None
    try:
        instant = _instant(rec.get("ts"))
    except ValueError:
        raise ValueError(f"call_id {_shown(rec.get('call_id'))}: ts {_shown(rec.get('ts'))} is no ISO 8601 "
                         f"timestamp, so budget {_shown(budget.name)} cannot read its window") from None
    label = f"{instant.year:04d}-{instant.month:02d}"
    return label + f"-{instant.day:02d}" if budget.window == "day" else label
