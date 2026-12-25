"""v1.6 RouterBench converter contract (DESIGN 12.6), written before the converter exists.

The converter is a script outside the package (``evidence/routerbench/convert.py``),
so it is loaded from its path by an autouse fixture before any other test code runs.
The tests were held under a module-level strict xfail until the converter landed;
the implementing commit removed that marker. Only the tests that build a real frame
need pandas; they skip without it.
"""

import hashlib
import importlib.util
import io
import json
import math
import os
import pickle
import pickletools
import sys
import types
from pathlib import Path

import pytest

from model_routing import evaluate, outcomes_from_rows

SCRIPT = Path(__file__).resolve().parents[1] / "evidence" / "routerbench" / "convert.py"
REAL_COLUMNS = [
    "WizardLM/WizardLM-13B-V1.2", "claude-instant-v1", "claude-v1", "claude-v2",
    "gpt-3.5-turbo-1106", "gpt-4-1106-preview", "meta/code-llama-instruct-34b-chat",
    "meta/llama-2-70b-chat", "mistralai/mistral-7b-chat", "mistralai/mixtral-8x7b-chat",
    "zero-one-ai/Yi-34B-Chat"]
PINNED_GLOBALS = {
    ("builtins", "slice"), ("numpy", "dtype"), ("numpy", "ndarray"),
    ("numpy.core.multiarray", "_reconstruct"), ("numpy.core.numeric", "_frombuffer"),
    ("pandas._libs.internals", "_unpickle_block"), ("pandas.core.frame", "DataFrame"),
    ("pandas.core.indexes.base", "Index"), ("pandas.core.indexes.base", "_new_Index"),
    ("pandas.core.indexes.range", "RangeIndex"),
    ("pandas.core.internals.managers", "BlockManager")}
CALLED = []


def load_cv():
    if not SCRIPT.is_file():
        raise ModuleNotFoundError(f"no converter at {SCRIPT.name}")
    spec = importlib.util.spec_from_file_location("routerbench_convert", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(autouse=True)
def cv():
    return load_cv()


def mark_called(*args):
    CALLED.append(args)
    return "ran"


class Payload:
    """Unpickling this calls ``target(*args)``; a restricted loader must refuse it first."""

    def __init__(self, target, *args):
        self.target, self.args = target, args

    def __reduce__(self):
        return self.target, self.args


def columns(rows, models=("claude-v2", "meta/llama-2-70b-chat")):
    """rows: (sample_id, eval_name, {model: (score, cost)})."""
    out = {"sample_id": [r[0] for r in rows], "eval_name": [r[1] for r in rows]}
    for m in models:
        out[m] = [r[2][m][0] for r in rows]
        out[m + "|total_cost"] = [r[2][m][1] for r in rows]
    return out


def binary_task(name, n, prefix=None):
    prefix = prefix or name
    return [(f"{prefix}.{i}", name, {"claude-v2": (1.0, 0.002), "meta/llama-2-70b-chat":
                                     (float(i % 2), 0.0005)}) for i in range(n)]


# Pinned source -------------------------------------------------------------

def test_source_is_pinned(cv):
    assert cv.REVISION == "784021482c3f320c6619ed4b3bb3b41a21424fcb"
    assert cv.FILENAME == "routerbench_0shot.pkl"
    assert cv.SIZE == 99567659
    assert cv.SHA256 == "ba4f77f19517610a707c374e99322d7750c30fc4ae7ff5527888595a1e65d36d"
    assert cv.URL == ("https://huggingface.co/datasets/withmartian/routerbench/resolve/"
                      "784021482c3f320c6619ed4b3bb3b41a21424fcb/routerbench_0shot.pkl")


def test_default_cache_is_outside_the_repo(cv):
    path = cv.default_cache_dir()
    assert path == Path.home() / ".cache" / "ai-model-routing-evidence" / "routerbench"
    assert SCRIPT.parents[2] not in path.parents


def test_verify_accepts_matching_size_and_hash(cv, tmp_path):
    f = tmp_path / "x.pkl"
    f.write_bytes(b"routerbench")
    cv.verify(f, size=11, sha256=hashlib.sha256(b"routerbench").hexdigest())


@pytest.mark.parametrize("size,digest", [(12, None), (11, "0" * 64)])
def test_verify_rejects_a_wrong_size_or_hash(cv, tmp_path, size, digest):
    f = tmp_path / "x.pkl"
    f.write_bytes(b"routerbench")
    digest = digest or hashlib.sha256(b"routerbench").hexdigest()
    with pytest.raises(ValueError, match=str(size) if size != 11 else "0" * 64):
        cv.verify(f, size=size, sha256=digest)


def test_fetch_reuses_a_verified_file_without_network(cv, tmp_path, monkeypatch):
    f = tmp_path / cv.FILENAME
    f.write_bytes(b"cached")
    monkeypatch.setattr(cv, "SIZE", 6)
    monkeypatch.setattr(cv, "SHA256", hashlib.sha256(b"cached").hexdigest())

    def no_network(*a, **k):
        raise AssertionError("fetch must not download a file that already verifies")
    monkeypatch.setattr(cv.urllib.request, "urlopen", no_network)
    assert cv.fetch(tmp_path) == f


def test_fetch_downloads_to_part_then_renames_only_after_verify(cv, tmp_path, monkeypatch):
    monkeypatch.setattr(cv, "SIZE", 5)
    monkeypatch.setattr(cv, "SHA256", hashlib.sha256(b"fresh").hexdigest())
    monkeypatch.setattr(cv.urllib.request, "urlopen", lambda url, timeout=None: io.BytesIO(b"fresh"))
    assert cv.fetch(tmp_path).read_bytes() == b"fresh"
    assert not (tmp_path / (cv.FILENAME + ".part")).exists()
    monkeypatch.setattr(cv.urllib.request, "urlopen", lambda url, timeout=None: io.BytesIO(b"other"))
    with pytest.raises(ValueError):
        cv.fetch(tmp_path / "second")
    assert not (tmp_path / "second" / cv.FILENAME).exists()
    assert not (tmp_path / "second" / (cv.FILENAME + ".part")).exists()


def test_fetch_states_its_retries_in_12_6():
    # v1.825 (row E28c): the job calls it, so it follows the 12.13 retry rule (tests/test_evidence_download_retries.py)
    design = (Path(__file__).resolve().parents[1] / "DESIGN.md").read_text(encoding="utf-8")
    section = design.split("\n### 12.6 ", 1)[1].split("\n### ", 1)[0]
    assert section.count("from v1.825 (row E28c) a failed download is tried up to `ATTEMPTS = 3` times, the last "
                         "error raised as an `OSError` naming the file, by the 12.13 retry rule, since the "
                         "`evidence` job calls it") == 1


def test_fetch_refuses_a_present_file_that_fails_verify(cv, tmp_path, monkeypatch):
    (tmp_path / cv.FILENAME).write_bytes(b"tampered")
    monkeypatch.setattr(cv.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(b"x"))
    with pytest.raises(ValueError, match=cv.FILENAME):
        cv.fetch(tmp_path)
    assert (tmp_path / cv.FILENAME).read_bytes() == b"tampered"


# Restricted unpickling -------------------------------------------------------

def test_allow_list_is_exactly_the_pinned_files_globals(cv):
    assert set(cv.ALLOWED_GLOBALS) == PINNED_GLOBALS
    assert all(isinstance(m, str) and isinstance(n, str) for m, n in cv.ALLOWED_GLOBALS)


@pytest.mark.parametrize("protocol", range(pickle.HIGHEST_PROTOCOL + 1))
def test_a_disallowed_callable_is_refused_before_it_runs(cv, protocol):
    CALLED.clear()
    blob = pickle.dumps(Payload(mark_called, "x"), protocol=protocol)
    with pytest.raises(pickle.UnpicklingError, match="mark_called"):
        cv.restricted_load(io.BytesIO(blob))
    assert CALLED == []


@pytest.mark.parametrize("module,name", [
    ("os", "system"), ("builtins", "eval"), ("builtins", "exec"), ("builtins", "getattr"),
    ("builtins", "__import__"), ("subprocess", "Popen"), ("numpy", "load"),
    ("numpy.testing._private.utils", "runstring"), ("pandas.io.pickle", "read_pickle"),
    ("pandas.core.frame", "eval"), ("numpy.core.multiarray", "scalar")])
def test_dangerous_and_lookalike_globals_are_refused(cv, module, name):
    blob = b"\x80\x02c" + f"{module}\n{name}\n".encode() + b")R."
    with pytest.raises(pickle.UnpicklingError, match=f"{module}.{name}".replace(".", r"\.")):
        cv.restricted_load(io.BytesIO(blob))


def test_an_allowed_global_loads(cv):
    assert cv.restricted_load(io.BytesIO(pickle.dumps(slice(1, 9, 2), protocol=5))) == slice(1, 9, 2)


def test_python2_names_are_not_mapped_onto_allowed_ones(cv):
    blob = pickle.dumps(slice(1, 9, 2), protocol=2)
    assert b"__builtin__" in blob
    with pytest.raises(pickle.UnpicklingError, match="__builtin__"):
        cv.restricted_load(io.BytesIO(blob))


def test_persistent_ids_are_refused(cv):
    blob = b"\x80\x02X\x03\x00\x00\x00pid" + b"Q."
    pickletools.dis(blob, out=io.StringIO())
    with pytest.raises(pickle.UnpicklingError):
        cv.restricted_load(io.BytesIO(blob))


# NumPy's moved core (DESIGN 12.6 v1.833, row CI39) ---------------------------

CORE_PAIRS = [("numpy.core.multiarray", "_reconstruct"), ("numpy.core.numeric", "_frombuffer")]


def global_blob(module, name):
    """A protocol 2 pickle that is just one GLOBAL opcode: loading it returns what find_class resolves."""
    return b"\x80\x02c" + f"{module}\n{name}\n".encode() + b"."


def fake_numpy(monkeypatch, moved=True, old=True):
    """Fake numpy modules in sys.modules (monkeypatch restores the real ones): `numpy._core.<m>` and `numpy.core.<m>`
    each hold, for every listed pair and for `scalar`, a distinct marker naming its own path, and a module left out is
    None, which makes its import raise ModuleNotFoundError, as a NumPy without it does."""
    package = types.ModuleType("numpy")
    package.__path__ = []
    monkeypatch.setitem(sys.modules, "numpy", package)
    for root, present in (("numpy._core", moved), ("numpy.core", old)):
        if not present:
            monkeypatch.setitem(sys.modules, root, None)
            for sub in ("multiarray", "numeric"):
                monkeypatch.setitem(sys.modules, f"{root}.{sub}", None)
            continue
        parent = types.ModuleType(root)
        parent.__path__ = []
        monkeypatch.setitem(sys.modules, root, parent)
        for sub in ("multiarray", "numeric"):
            module = types.ModuleType(f"{root}.{sub}")
            for name in ("_reconstruct", "_frombuffer", "scalar"):
                setattr(module, name, f"{root}.{sub}.{name}")
            monkeypatch.setitem(sys.modules, f"{root}.{sub}", module)


@pytest.mark.parametrize("module,name", CORE_PAIRS)
def test_a_listed_numpy_core_global_resolves_through_numpy_core_moved(cv, monkeypatch, module, name):
    # v1.833 (row CI39): with no numpy.core at all, the listed name is read through numpy._core
    fake_numpy(monkeypatch, moved=True, old=False)
    moved = "numpy._core." + module[len("numpy.core."):]
    assert cv.restricted_load(io.BytesIO(global_blob(module, name))) == f"{moved}.{name}"


@pytest.mark.parametrize("module,name", CORE_PAIRS)
def test_numpy_core_moved_wins_when_both_import(cv, monkeypatch, module, name):
    # v1.833: a NumPy 2 keeps the deprecated numpy.core beside numpy._core; the moved name is read, not the old one
    fake_numpy(monkeypatch, moved=True, old=True)
    moved = "numpy._core." + module[len("numpy.core."):]
    assert cv.restricted_load(io.BytesIO(global_blob(module, name))) == f"{moved}.{name}"


@pytest.mark.parametrize("module,name", CORE_PAIRS)
def test_a_numpy_with_no_moved_core_reads_the_name_as_written(cv, monkeypatch, module, name):
    # v1.833: only a ModuleNotFoundError for numpy._core.<m> falls back to the name as the file writes it
    fake_numpy(monkeypatch, moved=False, old=True)
    assert cv.restricted_load(io.BytesIO(global_blob(module, name))) == f"{module}.{name}"


def test_neither_core_is_a_value_error_naming_the_file(cv, monkeypatch, tmp_path):
    fake_numpy(monkeypatch, moved=False, old=False)
    path = tmp_path / "core.pkl"
    path.write_bytes(global_blob("numpy.core.numeric", "_frombuffer"))
    with pytest.raises(ValueError, match="core.pkl does not unpickle: ModuleNotFoundError"):
        cv.load_frame(path)


@pytest.mark.parametrize("module,name", [
    ("numpy._core.numeric", "_frombuffer"), ("numpy._core.multiarray", "_reconstruct"),
    ("numpy._core.multiarray", "scalar"), ("numpy.core.multiarray", "scalar")])
def test_the_redirect_reaches_no_name_the_list_lacks(cv, monkeypatch, module, name):
    # v1.833: the list is checked as the file writes the name, before any redirect, so a numpy._core name in a pickle
    # and a numpy.core name off the list are refused even when the fake modules hold them
    fake_numpy(monkeypatch, moved=True, old=True)
    with pytest.raises(pickle.UnpicklingError, match=f"refused global {module}.{name}".replace(".", r"\.")):
        cv.restricted_load(io.BytesIO(global_blob(module, name)))
    assert set(cv.ALLOWED_GLOBALS) == PINNED_GLOBALS


def test_design_12_6_states_the_moved_core():
    # v1.833 (row CI39): the bullet, its two release-note pages, the choice and the measured matrix
    design = (Path(__file__).resolve().parents[1] / "DESIGN.md").read_text(encoding="utf-8")
    section = design.split("\n### 12.6 ", 1)[1].split("\n### ", 1)[0]
    bullets = [line for line in section.split("\n") if line.startswith("- NumPy's moved core (v1.833, row CI39): ")]
    assert len(bullets) == 1
    bullet = bullets[0]
    # from v1.834 (row T104) the first phrase ends at its comma, where the clause on which listed name warns begins
    for phrase in ("NumPy 2.0.0 renamed `numpy.core` to `numpy._core`, and reading a name through `numpy.core` gives a "
                   "`DeprecationWarning` (https://numpy.org/doc/stable/release/2.0.0-notes.html, gh-24634),",
                   "https://numpy.org/doc/stable/release/2.5.0-notes.html",
                   "So, after the list check, `find_class` resolves a `numpy.core.<m>` pair through `numpy._core.<m>`, "
                   "the same name, and as written only when that import raises `ModuleNotFoundError`",
                   "`ALLOWED_GLOBALS` keeps the 11 pairs as the file references them, so a `numpy._core.<m>` name in a "
                   "pickle is still refused",
                   "(sha256 `d76ab44ea67f630f985809eb7c539f7fa276176c15a23874ea70b95afffff8b9`)",
                   "Bounding numpy in the `evidence` extra was the other way; it is not taken,"):
        assert bullet.count(phrase) == 1, phrase
    lines = section.split("\n")
    assert lines[lines.index(bullet) - 1].startswith("- `RestrictedUnpickler(pickle.Unpickler)`, ")


def test_the_changelog_holds_v1_833_and_its_clause_left_the_status_line():
    # v1.833 (row CI39): the CHANGELOG line under DOC24's 600 bytes, and the Status clause, which pushed v1.828's out;
    # named test_the_changelog_ends_with_v1_833_and_the_status_line_leads_with_it until v1.834 (row T104), whose
    # CHANGELOG line follows it and whose Status clause leads, and test_the_changelog_holds_v1_833_and_the_status_line_
    # keeps_its_clause until v1.838 (row T108), whose clause pushed v1.833's out of the line
    root = Path(__file__).resolve().parents[1]
    # one further from the end from v1.835 (row T105), whose CHANGELOG line ends the file
    # one further from the end from v1.836 (row HEALTH1a), whose CHANGELOG line ends the file
    # one further from the end from v1.837 (row T107), whose CHANGELOG line ends the file
    # one further from the end from v1.838 (row T108), whose CHANGELOG line ends the file
    # one further from the end from v1.839 (row HEALTH1b), whose CHANGELOG line ends the file
    # one further from the end from v1.840 (row HEALTH1c), whose CHANGELOG line ends the file
    # one further from the end from v1.841 (row T109), whose CHANGELOG line ends the file
    # one further from the end from v1.842 (row CI40), whose CHANGELOG line ends the file
    # one further from the end from v1.843 (row T110), whose CHANGELOG line ends the file
    # one further from the end from v1.844 (row E28e), whose CHANGELOG line ends the file
    # one further from the end from v1.845 (row T111), whose CHANGELOG line ends the file
    # one further from the end from v1.846 (row CI25), whose CHANGELOG line ends the file
    # one further from the end from v1.847 (row T112), whose CHANGELOG line ends the file
    # one further from the end from v1.848 (row T113), whose CHANGELOG line ends the file
    # one further from the end from v1.849 (row T114), whose CHANGELOG line ends the file
    # one further from the end from v1.850 (row DOC70), whose CHANGELOG line ends the file
    # one further from the end from v1.851 (row T115), whose CHANGELOG line ends the file
    # one further from the end from v1.852 (row T116), whose CHANGELOG line ends the file
    # one further from the end from v1.853 (row T117), whose CHANGELOG line ends the file
    # one further from the end from v1.854 (row E28f), whose CHANGELOG line ends the file
    # one further from the end from v1.855 (row T119), whose CHANGELOG line ends the file
    # one further from the end from v1.856 (row T120), whose CHANGELOG line ends the file
    # one further from the end from v1.857 (row E29a), whose CHANGELOG line ends the file
    # one further from the end from v1.858 (row E29b), whose CHANGELOG line ends the file
    # one further from the end from v1.859 (row T121), whose CHANGELOG line ends the file
    # one further from the end from v1.860 (row T122), whose CHANGELOG line ends the file
    # one further from the end from v1.861 (row E29c), whose CHANGELOG line ends the file
    # one further from the end from v1.862 (row DOC71), whose CHANGELOG line ends the file
    # one further from the end from v1.863 (row E30a), whose CHANGELOG line ends the file
    # one further from the end from v1.864 (row T124), whose CHANGELOG line ends the file
    # one further from the end from v1.865 (row DOC75), whose CHANGELOG line ends the file
    # one further from the end from v1.866 (row T125), whose CHANGELOG line ends the file
    # one further from the end from v1.867 (row E30b), whose CHANGELOG line ends the file
    # one further from the end from v1.868 (row E30c), whose CHANGELOG line ends the file
    # one further from the end from v1.869 (row DOC72), whose CHANGELOG line ends the file
    # one further from the end from v1.870 (row DOC73), whose CHANGELOG line ends the file
    # one further from the end from v1.871 (row HEALTH2), whose CHANGELOG line ends the file
    # one further from the end from v1.872 (row DOC76), whose CHANGELOG line ends the file
    # one further from the end from v1.873 (row BUDGET7a), whose CHANGELOG line ends the file
    # one further from the end from v1.874 (row T126), whose CHANGELOG line ends the file
    # one further from the end from v1.875 (row BUDGET7b), whose CHANGELOG line ends the file
    # two further from the end from v1.876 and v1.877 (rows DEADLINE1a and DEADLINE1b1), whose CHANGELOG lines
    # end the file
    last = (root / "CHANGELOG.md").read_text(encoding="utf-8").rstrip("\n").split("\n")[-276]
    assert last.startswith("- v1.833 (2026-12-06): spec, code and tests (12.6, row CI39). ")
    assert ("The RouterBench converter's `find_class` resolves a listed `numpy.core.<m>` global through "
            "`numpy._core.<m>`, NumPy 2.0's name for it, and as written only on a `ModuleNotFoundError`,") in last
    assert last.endswith(" No package module, workflow, README byte or results file changes.")
    assert len(last.encode("utf-8")) <= 600 and last.isascii()
    status = next(x for x in (root / "DESIGN.md").read_text(encoding="utf-8").split("\n") if x.startswith("Status: "))
    assert status.startswith("Status: v1.1108, 2026-12-25 (v1.1108, ")
    # its clause ended the line from v1.837 (row T107) and left it at v1.838 (row T108), so v1.834's ends it
    assert "; v1.833, " not in status and "so a NumPy without `numpy.core` still reads the pinned file" not in status
    # from v1.834 (row T104), whose clause pushed v1.829's off the line, v1.830's ended it; from v1.835 (row T105),
    # whose clause pushed v1.830's off, v1.831's ended it; from v1.837 (row T107), whose clause pushed v1.832's off,
    # v1.833's ended it; from v1.838 (row T108), whose clause pushed v1.833's off, v1.834's ended it; from v1.839
    # (row HEALTH1b), whose clause pushed v1.834's off, v1.835's ended it; from v1.840 (row HEALTH1c), whose clause
    # pushed v1.835's off, v1.836's ends it
    # from v1.841 (row T109), whose clause pushed v1.836's off, v1.837's ends it
    # from v1.843 (row T110), whose clause pushed v1.838's off, v1.839's ends it
    # from v1.844 (row E28e), whose clause pushed v1.839's off, v1.840's ends it; from v1.845 (row T111) v1.841's;
    # from v1.846 (row CI25) v1.842's; from v1.847 (row T112) v1.843's; from v1.848 (row T113) v1.844's; from
    # v1.849 (row T114) v1.845's; from v1.850 (row DOC70) v1.846's
    # from v1.851 (row T115), whose clause pushed v1.846's off, v1.847's ends it
    # from v1.852 (row T116), whose clause pushed v1.847's off, v1.848's ends it
    # from v1.853 (row T117), whose clause pushed v1.848's off, v1.849's ends it
    # from v1.854 (row E28f), whose clause pushed v1.849's off, v1.850's ends it
    # from v1.855 (row T119), whose clause pushed v1.850's off, v1.851's ends it
    # from v1.856 (row T120), whose clause pushed v1.851's off, v1.852's ends it
    # from v1.857 (row E29a), whose clause pushed v1.852's off, v1.853's ends it
    # from v1.858 (row E29b), whose clause pushed v1.853's off, v1.854's ends it
    # from v1.859 (row T121), whose clause pushed v1.854's off, v1.855's ends it
    # from v1.860 (row T122), whose clause pushed v1.855's off, v1.856's ends it
    # from v1.861 (row E29c), whose clause pushed v1.856's off, v1.857's ends it
    # from v1.862 (row DOC71), whose clause pushed v1.857's off, v1.858's ends it
    # from v1.863 (row E30a), whose clause pushed v1.858's off, v1.859's ends it
    # from v1.864 (row T124), whose clause pushed v1.859's off, v1.860's ends it
    # from v1.865 (row DOC75), whose clause pushed v1.860's off, v1.861's ends it
    # from v1.866 (row T125), whose clause pushed v1.861's off, v1.862's ends it
    # from v1.867 (row E30b), whose clause pushed v1.862's off, v1.863's ends it
    # from v1.868 (row E30c), whose clause pushed v1.863's off, v1.864's ends it
    # from v1.869 (row DOC72), whose clause pushed v1.864's off, v1.865's ends it
    # from v1.870 (row DOC73), whose clause pushed v1.865's off, v1.866's ends it
    # from v1.871 (row HEALTH2), whose clause pushed v1.866's off, v1.867's ends it
    # from v1.872 (row DOC76), whose clause pushed v1.867's off, v1.868's ends it
    # from v1.873 (row BUDGET7a), whose clause pushed v1.868's off, v1.869's ends it
    # from v1.874 (row T126), whose clause pushed v1.869's off, v1.870's ends it
    # from v1.912 (row ENSEMBLE1b), whose clause pushed v1.907's off, v1.908's ends it
    assert status.endswith("`Executor` docstrings name a closing `RateLimited`'s `.health_moves` "
                           "(row HEALTH3c); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and "; v1.829, " not in status and "; v1.830, " not in status


# NumPy 1.26's stubs and the one error that falls back (DESIGN 12.6 v1.834, row T104) -------------------

def test_a_numpy_1_26_stub_gives_reconstruct_through_it_and_frombuffer_as_written(cv, monkeypatch):
    # v1.834 (row T104, review iter-737 should-fix 2): NumPy 1.26.1 to 1.26.4 ship numpy._core stubs with multiarray
    # and no numeric (https://numpy.org/doc/stable/release/1.26.1-notes.html), so the fallback is per module, not per
    # NumPy: _reconstruct is read through the stub and _frombuffer, on its ModuleNotFoundError, as the file writes it
    fake_numpy(monkeypatch, moved=True, old=True)
    monkeypatch.setitem(sys.modules, "numpy._core.numeric", None)
    assert sys.modules["numpy._core"] is not None and sys.modules["numpy._core.multiarray"] is not None
    blob = global_blob("numpy.core.multiarray", "_reconstruct")
    assert cv.restricted_load(io.BytesIO(blob)) == "numpy._core.multiarray._reconstruct"
    blob = global_blob("numpy.core.numeric", "_frombuffer")
    assert cv.restricted_load(io.BytesIO(blob)) == "numpy.core.numeric._frombuffer"


@pytest.mark.parametrize("module,name", CORE_PAIRS)
def test_a_moved_module_without_the_name_raises_and_is_not_read_as_written(cv, monkeypatch, tmp_path, module, name):
    # v1.834 (row T104, review iter-737 should-fix 2): only a ModuleNotFoundError falls back, so a numpy._core.<m>
    # that imports but lacks the listed name raises AttributeError though numpy.core.<m> holds it (an
    # `except Exception:` mutant would read it as written), and load_frame gives its ValueError naming the file
    fake_numpy(monkeypatch, moved=True, old=True)
    moved = "numpy._core." + module[len("numpy.core."):]
    monkeypatch.delattr(sys.modules[moved], name)
    assert getattr(sys.modules[module], name) == f"{module}.{name}"
    with pytest.raises(AttributeError):
        cv.restricted_load(io.BytesIO(global_blob(module, name)))
    path = tmp_path / "core.pkl"
    path.write_bytes(global_blob(module, name))
    with pytest.raises(ValueError, match="core.pkl does not unpickle: AttributeError"):
        cv.load_frame(path)


def test_design_12_6_and_the_converter_comment_say_what_numpy_1_26_holds():
    # v1.834 (row T104, review iter-737 should-fix 1, nits 1 and 2): the gloss of the fallback, which listed name
    # warns, and the redirect's reach, restated in the 12.6 bullet; the converter's comment restated beside it
    root = Path(__file__).resolve().parents[1]
    section = (root / "DESIGN.md").read_text(encoding="utf-8").split("\n### 12.6 ", 1)[1].split("\n### ", 1)[0]
    bullet = next(line for line in section.split("\n") if line.startswith("- NumPy's moved core (v1.833, row CI39): "))
    for phrase in ("gh-24634), though of the two listed names only `_frombuffer` does, as `numpy.core.multiarray` keeps "
                   "`_reconstruct` without one for old pickles (from v1.834, row T104, measured on numpy 2.2.6 and "
                   "2.5.5);",
                   "as written only when that import raises `ModuleNotFoundError` (from v1.834, row T104: a NumPy whose "
                   "`numpy._core` lacks that module; 1.26.0 and earlier have no `numpy._core`, and 1.26.1 to 1.26.4 "
                   "ship stubs of it with `multiarray` and no `numeric`, "
                   "https://numpy.org/doc/stable/release/1.26.1-notes.html, so there `_reconstruct` is read through "
                   "the stub, the same object, and `_frombuffer` as written);",
                   # from v1.835 (row T105, review iter-738 nit 1) "of that import" reads "of that resolution"
                   "an `AttributeError` or any other error of that resolution, ",
                   "the redirect reaches no global but the two listed ones, under the moved module."):
        assert bullet.count(phrase) == 1, phrase
    for stale in ("(a NumPy with no `numpy._core`)", "reaches no name the list lacks"):
        assert stale not in bullet, stale
    source = SCRIPT.read_text(encoding="utf-8")
    assert source.count("# no such numpy._core.<m> (none before 1.26.1; 1.26's stubs have no numeric): read as written") == 1
    assert "a NumPy before 2.0 has no numpy._core" not in source


def test_the_changelog_holds_v1_834_and_its_clause_left_the_status_line():
    # v1.834 (row T104): the CHANGELOG line under DOC24's 600 bytes, and the Status clause, which pushed v1.829's out;
    # named test_the_changelog_ends_with_v1_834_and_the_status_line_leads_with_it until v1.835 (row T105), whose
    # CHANGELOG line follows it and whose Status clause leads, and test_the_changelog_holds_v1_834_and_the_status_line_
    # keeps_its_clause until v1.839 (row HEALTH1b), whose clause pushed v1.834's out of the line
    root = Path(__file__).resolve().parents[1]
    # one further from the end from v1.836 (row HEALTH1a), whose CHANGELOG line ends the file
    # one further from the end from v1.837 (row T107), whose CHANGELOG line ends the file
    # one further from the end from v1.838 (row T108), whose CHANGELOG line ends the file
    # one further from the end from v1.839 (row HEALTH1b), whose CHANGELOG line ends the file
    # one further from the end from v1.840 (row HEALTH1c), whose CHANGELOG line ends the file
    # one further from the end from v1.841 (row T109), whose CHANGELOG line ends the file
    # one further from the end from v1.842 (row CI40), whose CHANGELOG line ends the file
    # one further from the end from v1.843 (row T110), whose CHANGELOG line ends the file
    # one further from the end from v1.844 (row E28e), whose CHANGELOG line ends the file
    # one further from the end from v1.845 (row T111), whose CHANGELOG line ends the file
    # one further from the end from v1.846 (row CI25), whose CHANGELOG line ends the file
    # one further from the end from v1.847 (row T112), whose CHANGELOG line ends the file
    # one further from the end from v1.848 (row T113), whose CHANGELOG line ends the file
    # one further from the end from v1.849 (row T114), whose CHANGELOG line ends the file
    # one further from the end from v1.850 (row DOC70), whose CHANGELOG line ends the file
    # one further from the end from v1.851 (row T115), whose CHANGELOG line ends the file
    # one further from the end from v1.852 (row T116), whose CHANGELOG line ends the file
    # one further from the end from v1.853 (row T117), whose CHANGELOG line ends the file
    # one further from the end from v1.854 (row E28f), whose CHANGELOG line ends the file
    # one further from the end from v1.855 (row T119), whose CHANGELOG line ends the file
    # one further from the end from v1.856 (row T120), whose CHANGELOG line ends the file
    # one further from the end from v1.857 (row E29a), whose CHANGELOG line ends the file
    # one further from the end from v1.858 (row E29b), whose CHANGELOG line ends the file
    # one further from the end from v1.859 (row T121), whose CHANGELOG line ends the file
    # one further from the end from v1.860 (row T122), whose CHANGELOG line ends the file
    # one further from the end from v1.861 (row E29c), whose CHANGELOG line ends the file
    # one further from the end from v1.862 (row DOC71), whose CHANGELOG line ends the file
    # one further from the end from v1.863 (row E30a), whose CHANGELOG line ends the file
    # one further from the end from v1.864 (row T124), whose CHANGELOG line ends the file
    # one further from the end from v1.865 (row DOC75), whose CHANGELOG line ends the file
    # one further from the end from v1.866 (row T125), whose CHANGELOG line ends the file
    # one further from the end from v1.867 (row E30b), whose CHANGELOG line ends the file
    # one further from the end from v1.868 (row E30c), whose CHANGELOG line ends the file
    # one further from the end from v1.869 (row DOC72), whose CHANGELOG line ends the file
    # one further from the end from v1.870 (row DOC73), whose CHANGELOG line ends the file
    # one further from the end from v1.871 (row HEALTH2), whose CHANGELOG line ends the file
    # one further from the end from v1.872 (row DOC76), whose CHANGELOG line ends the file
    # one further from the end from v1.873 (row BUDGET7a), whose CHANGELOG line ends the file
    # one further from the end from v1.874 (row T126), whose CHANGELOG line ends the file
    # one further from the end from v1.875 (row BUDGET7b), whose CHANGELOG line ends the file
    # two further from the end from v1.876 and v1.877 (rows DEADLINE1a and DEADLINE1b1), whose CHANGELOG lines
    # end the file
    last = (root / "CHANGELOG.md").read_text(encoding="utf-8").rstrip("\n").split("\n")[-275]
    assert last.startswith("- v1.834 (2026-12-06): docs and tests (12.6, row T104, review iter-737 should-fix 1 and 2, "
                           "nits 1 and 2). ")
    assert ("NumPy 1.26.1 to 1.26.4 ship `numpy._core` stubs with `multiarray` and no `numeric`, so there "
            "`_reconstruct` is read through the stub and `_frombuffer` as written,") in last
    assert last.endswith(" No package module, workflow, README byte or results file changes.")
    assert len(last.encode("utf-8")) <= 600 and last.isascii()
    status = next(x for x in (root / "DESIGN.md").read_text(encoding="utf-8").split("\n") if x.startswith("Status: "))
    assert status.startswith("Status: v1.1108, 2026-12-25 (v1.1108, ")
    # its clause ended the line from v1.838 (row T108) and left it at v1.839 (row HEALTH1b), so v1.835's ends it
    assert "; v1.834, " not in status and "stubs hold `multiarray` and no `numeric`" not in status
    # from v1.835 (row T105), whose clause pushed v1.830's off the line, v1.831's ended it; v1.834's ended it from
    # v1.838 and v1.835's ended it from v1.839; v1.836's ends it from v1.840 (row HEALTH1c)
    # from v1.841 (row T109), whose clause pushed v1.836's off, v1.837's ends it
    # from v1.843 (row T110), whose clause pushed v1.838's off, v1.839's ends it
    # from v1.844 (row E28e), whose clause pushed v1.839's off, v1.840's ends it; from v1.845 (row T111) v1.841's;
    # from v1.846 (row CI25) v1.842's; from v1.847 (row T112) v1.843's; from v1.848 (row T113) v1.844's; from
    # v1.849 (row T114) v1.845's; from v1.850 (row DOC70) v1.846's
    # from v1.851 (row T115), whose clause pushed v1.846's off, v1.847's ends it
    # from v1.852 (row T116), whose clause pushed v1.847's off, v1.848's ends it
    # from v1.853 (row T117), whose clause pushed v1.848's off, v1.849's ends it
    # from v1.854 (row E28f), whose clause pushed v1.849's off, v1.850's ends it
    # from v1.855 (row T119), whose clause pushed v1.850's off, v1.851's ends it
    # from v1.856 (row T120), whose clause pushed v1.851's off, v1.852's ends it
    # from v1.857 (row E29a), whose clause pushed v1.852's off, v1.853's ends it
    # from v1.858 (row E29b), whose clause pushed v1.853's off, v1.854's ends it
    # from v1.859 (row T121), whose clause pushed v1.854's off, v1.855's ends it
    # from v1.860 (row T122), whose clause pushed v1.855's off, v1.856's ends it
    # from v1.861 (row E29c), whose clause pushed v1.856's off, v1.857's ends it
    # from v1.862 (row DOC71), whose clause pushed v1.857's off, v1.858's ends it
    # from v1.863 (row E30a), whose clause pushed v1.858's off, v1.859's ends it
    # from v1.864 (row T124), whose clause pushed v1.859's off, v1.860's ends it
    # from v1.865 (row DOC75), whose clause pushed v1.860's off, v1.861's ends it
    # from v1.866 (row T125), whose clause pushed v1.861's off, v1.862's ends it
    # from v1.867 (row E30b), whose clause pushed v1.862's off, v1.863's ends it
    # from v1.868 (row E30c), whose clause pushed v1.863's off, v1.864's ends it
    # from v1.869 (row DOC72), whose clause pushed v1.864's off, v1.865's ends it
    # from v1.870 (row DOC73), whose clause pushed v1.865's off, v1.866's ends it
    # from v1.871 (row HEALTH2), whose clause pushed v1.866's off, v1.867's ends it
    # from v1.872 (row DOC76), whose clause pushed v1.867's off, v1.868's ends it
    # from v1.873 (row BUDGET7a), whose clause pushed v1.868's off, v1.869's ends it
    # from v1.874 (row T126), whose clause pushed v1.869's off, v1.870's ends it
    # from v1.912 (row ENSEMBLE1b), whose clause pushed v1.907's off, v1.908's ends it
    assert status.endswith("`Executor` docstrings name a closing `RateLimited`'s `.health_moves` "
                           "(row HEALTH3c); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and "; v1.829, " not in status and "; v1.830, " not in status


# A plain ImportError of the moved module is not caught either (DESIGN 12.6 v1.835, row T105) -------------------

class _RefusingFinder:
    """A meta path finder whose find_spec raises a plain ImportError for one module name, as a moved module whose
    import fails for a reason other than its absence (a broken extension, say) does; it finds nothing else."""

    def __init__(self, refused):
        self.refused = refused

    def find_spec(self, fullname, path=None, target=None):
        if fullname == self.refused:
            raise ImportError(f"cannot load {fullname}")
        return None


@pytest.mark.parametrize("where", ["lookup", "import"])
@pytest.mark.parametrize("module,name", CORE_PAIRS)
def test_an_import_error_of_the_moved_module_raises_and_is_not_read_as_written(
        cv, monkeypatch, tmp_path, module, name, where):
    # v1.835 (row T105, review iter-738 nit 1): only a ModuleNotFoundError falls back, so a plain ImportError of the
    # moved module, from the name's lookup (a module __getattr__ that raises it, as a lazy loader may) or from the
    # import (a finder that raises it), is not read as written though numpy.core.<m> holds the name (an
    # `except ImportError:` mutant would read it so), and load_frame gives its ValueError naming the file
    fake_numpy(monkeypatch, moved=True, old=True)
    moved = "numpy._core." + module[len("numpy.core."):]
    if where == "lookup":
        monkeypatch.delattr(sys.modules[moved], name)

        def refuse(attr):
            raise ImportError(f"cannot load {moved}.{attr}")

        monkeypatch.setattr(sys.modules[moved], "__getattr__", refuse, raising=False)
    else:
        monkeypatch.delitem(sys.modules, moved)
        monkeypatch.setattr(sys, "meta_path", [_RefusingFinder(moved), *sys.meta_path])
    assert getattr(sys.modules[module], name) == f"{module}.{name}"
    with pytest.raises(ImportError, match=f"cannot load {moved}".replace(".", r"\.")) as raised:
        cv.restricted_load(io.BytesIO(global_blob(module, name)))
    assert type(raised.value) is ImportError
    path = tmp_path / "core.pkl"
    path.write_bytes(global_blob(module, name))
    with pytest.raises(ValueError, match="core.pkl does not unpickle: ImportError: cannot load numpy"):
        cv.load_frame(path)


def test_design_12_6_says_an_import_error_is_not_caught_and_the_comment_says_which_name_warns():
    # v1.835 (row T105, review iter-738 nits 1 and 2): the clause names the resolution, not the import, and a plain
    # ImportError; the converter's comment says which listed name warns, not that every read of the old name does
    root = Path(__file__).resolve().parents[1]
    section = (root / "DESIGN.md").read_text(encoding="utf-8").split("\n### 12.6 ", 1)[1].split("\n### ", 1)[0]
    bullet = next(line for line in section.split("\n") if line.startswith("- NumPy's moved core (v1.833, row CI39): "))
    assert bullet.count("an `AttributeError` or any other error of that resolution, such as a plain `ImportError` "
                        "from the import or from the name's lookup (from v1.835, row T105), is not caught, so "
                        "`load_frame` gives its `ValueError` naming the file.") == 1
    assert "of that import" not in bullet
    source = SCRIPT.read_text(encoding="utf-8")
    assert source.count("            # NumPy 2.0 renamed numpy.core to numpy._core; of the two listed names only "
                        "_frombuffer warns when read\n            # through numpy.core (DESIGN.md 12.6 v1.833)\n") == 1
    assert "warns on the old name" not in source


def test_the_changelog_holds_v1_835_and_its_clause_left_the_status_line():
    # v1.835 (row T105): the CHANGELOG line under DOC24's 600 bytes, and the Status clause, which pushed v1.830's out;
    # named test_the_changelog_ends_with_v1_835_and_the_status_line_leads_with_it until v1.836 (row HEALTH1a), whose
    # CHANGELOG line follows it and whose Status clause leads, and test_the_changelog_holds_v1_835_and_the_status_line_
    # keeps_its_clause until v1.840 (row HEALTH1c), whose clause pushed v1.835's out of the line
    root = Path(__file__).resolve().parents[1]
    # one further from the end from v1.836 (row HEALTH1a), whose CHANGELOG line ends the file
    # one further from the end from v1.837 (row T107), whose CHANGELOG line ends the file
    # one further from the end from v1.838 (row T108), whose CHANGELOG line ends the file
    # one further from the end from v1.839 (row HEALTH1b), whose CHANGELOG line ends the file
    # one further from the end from v1.840 (row HEALTH1c), whose CHANGELOG line ends the file
    # one further from the end from v1.841 (row T109), whose CHANGELOG line ends the file
    # one further from the end from v1.842 (row CI40), whose CHANGELOG line ends the file
    # one further from the end from v1.843 (row T110), whose CHANGELOG line ends the file
    # one further from the end from v1.844 (row E28e), whose CHANGELOG line ends the file
    # one further from the end from v1.845 (row T111), whose CHANGELOG line ends the file
    # one further from the end from v1.846 (row CI25), whose CHANGELOG line ends the file
    # one further from the end from v1.847 (row T112), whose CHANGELOG line ends the file
    # one further from the end from v1.848 (row T113), whose CHANGELOG line ends the file
    # one further from the end from v1.849 (row T114), whose CHANGELOG line ends the file
    # one further from the end from v1.850 (row DOC70), whose CHANGELOG line ends the file
    # one further from the end from v1.851 (row T115), whose CHANGELOG line ends the file
    # one further from the end from v1.852 (row T116), whose CHANGELOG line ends the file
    # one further from the end from v1.853 (row T117), whose CHANGELOG line ends the file
    # one further from the end from v1.854 (row E28f), whose CHANGELOG line ends the file
    # one further from the end from v1.855 (row T119), whose CHANGELOG line ends the file
    # one further from the end from v1.856 (row T120), whose CHANGELOG line ends the file
    # one further from the end from v1.857 (row E29a), whose CHANGELOG line ends the file
    # one further from the end from v1.858 (row E29b), whose CHANGELOG line ends the file
    # one further from the end from v1.859 (row T121), whose CHANGELOG line ends the file
    # one further from the end from v1.860 (row T122), whose CHANGELOG line ends the file
    # one further from the end from v1.861 (row E29c), whose CHANGELOG line ends the file
    # one further from the end from v1.862 (row DOC71), whose CHANGELOG line ends the file
    # one further from the end from v1.863 (row E30a), whose CHANGELOG line ends the file
    # one further from the end from v1.864 (row T124), whose CHANGELOG line ends the file
    # one further from the end from v1.865 (row DOC75), whose CHANGELOG line ends the file
    # one further from the end from v1.866 (row T125), whose CHANGELOG line ends the file
    # one further from the end from v1.867 (row E30b), whose CHANGELOG line ends the file
    # one further from the end from v1.868 (row E30c), whose CHANGELOG line ends the file
    # one further from the end from v1.869 (row DOC72), whose CHANGELOG line ends the file
    # one further from the end from v1.870 (row DOC73), whose CHANGELOG line ends the file
    # one further from the end from v1.871 (row HEALTH2), whose CHANGELOG line ends the file
    # one further from the end from v1.872 (row DOC76), whose CHANGELOG line ends the file
    # one further from the end from v1.873 (row BUDGET7a), whose CHANGELOG line ends the file
    # one further from the end from v1.874 (row T126), whose CHANGELOG line ends the file
    # one further from the end from v1.875 (row BUDGET7b), whose CHANGELOG line ends the file
    # two further from the end from v1.876 and v1.877 (rows DEADLINE1a and DEADLINE1b1), whose CHANGELOG lines
    # end the file
    last = (root / "CHANGELOG.md").read_text(encoding="utf-8").rstrip("\n").split("\n")[-274]
    assert last.startswith("- v1.835 (2026-12-06): docs and tests (12.6, row T105, review iter-738 nits 1 and 2). ")
    assert ("an `AttributeError` or any other error of that resolution, a plain `ImportError` from the import or the "
            "name's lookup among them, is not caught,") in last
    assert "only `_frombuffer` warns when read through `numpy.core`." in last
    assert last.endswith(" No package module, workflow, README byte or results file changes.")
    assert len(last.encode("utf-8")) <= 600 and last.isascii()
    status = next(x for x in (root / "DESIGN.md").read_text(encoding="utf-8").split("\n") if x.startswith("Status: "))
    assert status.startswith("Status: v1.1108, 2026-12-25 (v1.1108, ")
    # its clause ended the line from v1.839 (row HEALTH1b) and left it at v1.840 (row HEALTH1c), so v1.836's ends it
    assert "; v1.835, " not in status and "says a plain `ImportError` of the moved module is not caught" not in status
    # from v1.841 (row T109), whose clause pushed v1.836's off, v1.837's ends it
    # from v1.843 (row T110), whose clause pushed v1.838's off, v1.839's ends it
    # from v1.844 (row E28e), whose clause pushed v1.839's off, v1.840's ends it; from v1.845 (row T111) v1.841's;
    # from v1.846 (row CI25) v1.842's; from v1.847 (row T112) v1.843's; from v1.848 (row T113) v1.844's; from
    # v1.849 (row T114) v1.845's; from v1.850 (row DOC70) v1.846's
    # from v1.851 (row T115), whose clause pushed v1.846's off, v1.847's ends it
    # from v1.852 (row T116), whose clause pushed v1.847's off, v1.848's ends it
    # from v1.853 (row T117), whose clause pushed v1.848's off, v1.849's ends it
    # from v1.854 (row E28f), whose clause pushed v1.849's off, v1.850's ends it
    # from v1.855 (row T119), whose clause pushed v1.850's off, v1.851's ends it
    # from v1.856 (row T120), whose clause pushed v1.851's off, v1.852's ends it
    # from v1.857 (row E29a), whose clause pushed v1.852's off, v1.853's ends it
    # from v1.858 (row E29b), whose clause pushed v1.853's off, v1.854's ends it
    # from v1.859 (row T121), whose clause pushed v1.854's off, v1.855's ends it
    # from v1.860 (row T122), whose clause pushed v1.855's off, v1.856's ends it
    # from v1.861 (row E29c), whose clause pushed v1.856's off, v1.857's ends it
    # from v1.862 (row DOC71), whose clause pushed v1.857's off, v1.858's ends it
    # from v1.863 (row E30a), whose clause pushed v1.858's off, v1.859's ends it
    # from v1.864 (row T124), whose clause pushed v1.859's off, v1.860's ends it
    # from v1.865 (row DOC75), whose clause pushed v1.860's off, v1.861's ends it
    # from v1.866 (row T125), whose clause pushed v1.861's off, v1.862's ends it
    # from v1.867 (row E30b), whose clause pushed v1.862's off, v1.863's ends it
    # from v1.868 (row E30c), whose clause pushed v1.863's off, v1.864's ends it
    # from v1.869 (row DOC72), whose clause pushed v1.864's off, v1.865's ends it
    # from v1.870 (row DOC73), whose clause pushed v1.865's off, v1.866's ends it
    # from v1.871 (row HEALTH2), whose clause pushed v1.866's off, v1.867's ends it
    # from v1.872 (row DOC76), whose clause pushed v1.867's off, v1.868's ends it
    # from v1.873 (row BUDGET7a), whose clause pushed v1.868's off, v1.869's ends it
    # from v1.874 (row T126), whose clause pushed v1.869's off, v1.870's ends it
    # from v1.912 (row ENSEMBLE1b), whose clause pushed v1.907's off, v1.908's ends it
    assert status.endswith("`Executor` docstrings name a closing `RateLimited`'s `.health_moves` "
                           "(row HEALTH3c); earlier versions are in CHANGELOG.md)")
    # from v1.836 (row HEALTH1a), whose clause pushed v1.831's off the line
    assert status.count("; v1.") == 4 and "; v1.830, " not in status and "; v1.831, " not in status


# Model IDs ---------------------------------------------------------------

def test_model_ids_are_provider_neutral_and_distinct(cv):
    ids = [cv.model_id(c) for c in REAL_COLUMNS]
    assert cv.model_id("claude-v2") == "anthropic/claude-v2"
    assert cv.model_id("gpt-4-1106-preview") == "openai/gpt-4-1106-preview"
    assert cv.model_id("meta/llama-2-70b-chat") == "meta/llama-2-70b-chat"
    assert len(set(ids)) == 11 and all(i.count("/") == 1 for i in ids)


@pytest.mark.parametrize("bad", ["mystery-model", "", "llama-2", "/", "meta/", "/llama", "a/b/c"])
def test_an_unknown_column_is_an_error_not_a_guess(cv, bad):
    with pytest.raises(ValueError):
        cv.model_id(bad)


def test_load_frame_reports_anything_but_a_refusal_as_value_error(cv, tmp_path):
    empty = tmp_path / "empty.pkl"
    empty.write_bytes(b"")
    with pytest.raises(ValueError, match="empty.pkl"):
        cv.load_frame(empty)
    bad_args = tmp_path / "bad.pkl"
    bad_args.write_bytes(b"\x80\x04cbuiltins\nslice\n(K\x01K\x02K\x03K\x04tR.")
    with pytest.raises(ValueError, match="bad.pkl"):
        cv.load_frame(bad_args)
    refused = tmp_path / "refused.pkl"
    refused.write_bytes(b"\x80\x02cos\nsystem\n)R.")
    with pytest.raises(pickle.UnpicklingError, match="os.system"):
        cv.load_frame(refused)


def test_a_non_frame_is_a_value_error(cv):
    with pytest.raises(ValueError, match="slice"):
        cv.frame_columns(slice(1, 2))


def test_negative_zero_cost_is_written_as_zero(cv):
    src = columns(binary_task("alpha", 2))
    src["claude-v2|total_cost"][0] = -0.0
    rows, _ = cv.convert(src, min_items=1)
    assert json.dumps(rows[0]["cost_usd"]) == "0.0"


# Conversion ------------------------------------------------------------------

def test_rows_are_the_complete_sorted_matrix(cv):
    rows, report = cv.convert(columns(binary_task("alpha", 3)), min_items=1)
    assert [list(r) for r in rows] == [["task", "item", "model", "correct", "cost_usd"]] * 6
    assert [(r["item"], r["model"], r["correct"], r["cost_usd"]) for r in rows] == [
        ("alpha.0", "anthropic/claude-v2", True, 0.002),
        ("alpha.0", "meta/llama-2-70b-chat", False, 0.0005),
        ("alpha.1", "anthropic/claude-v2", True, 0.002),
        ("alpha.1", "meta/llama-2-70b-chat", True, 0.0005),
        ("alpha.2", "anthropic/claude-v2", True, 0.002),
        ("alpha.2", "meta/llama-2-70b-chat", False, 0.0005)]
    assert all(r["task"] == "alpha" and type(r["correct"]) is bool and type(r["cost_usd"]) is float
               for r in rows)
    assert report == {"models": ["anthropic/claude-v2", "meta/llama-2-70b-chat"],
                      "kept": {"alpha": 3}, "dropped_graded": {}, "dropped_small": {}, "rows": 6}


def test_source_row_order_does_not_matter(cv):
    src = binary_task("beta", 5) + binary_task("alpha", 4)
    a = cv.convert(columns(src), min_items=1)
    b = cv.convert(columns(list(reversed(src))), min_items=1)
    assert a == b and list(a[1]["kept"]) == ["alpha", "beta"]


def graded_source():
    graded = [("g.0", "gsm", {"claude-v2": (0.75, 0.01), "meta/llama-2-70b-chat": (0.25, 0.001)}),
              ("g.1", "gsm", {"claude-v2": (1.0, 0.01), "meta/llama-2-70b-chat": (0.5, 0.001)})]
    return binary_task("alpha", 2) + graded


def test_graded_tasks_are_dropped_without_a_pass_score(cv):
    rows, report = cv.convert(columns(graded_source()), min_items=1)
    assert {r["task"] for r in rows} == {"alpha"}
    assert report["dropped_graded"] == {"gsm": 2} and report["kept"] == {"alpha": 2}


def test_a_pass_score_keeps_graded_tasks_and_thresholds_them(cv):
    rows, report = cv.convert(columns(graded_source()), pass_score=0.5, min_items=1)
    got = {(r["item"], r["model"]): r["correct"] for r in rows if r["task"] == "gsm"}
    assert got == {("g.0", "anthropic/claude-v2"): True, ("g.0", "meta/llama-2-70b-chat"): False,
                   ("g.1", "anthropic/claude-v2"): True, ("g.1", "meta/llama-2-70b-chat"): True}
    assert report["kept"] == {"alpha": 2, "gsm": 2} and report["dropped_graded"] == {}


@pytest.mark.parametrize("pass_score", [0.5, 1, 1e-9])
def test_binary_tasks_do_not_depend_on_the_pass_score(cv, pass_score):
    src = columns(binary_task("alpha", 6))
    assert cv.convert(src, pass_score=pass_score, min_items=1)[0] == cv.convert(src, min_items=1)[0]


def test_small_tasks_are_dropped_and_reported(cv):
    rows, report = cv.convert(columns(binary_task("big", 5) + binary_task("tiny", 4)), min_items=5)
    assert {r["task"] for r in rows} == {"big"}
    assert report["dropped_small"] == {"tiny": 4} and report["rows"] == 10


def test_default_min_items_is_100(cv):
    rows, report = cv.convert(columns(binary_task("t99", 99) + binary_task("t100", 100)))
    assert report["kept"] == {"t100": 100} and report["dropped_small"] == {"t99": 99}


def bad(cv, src, match, **kw):
    with pytest.raises(ValueError, match=match):
        cv.convert(src, **kw)


@pytest.mark.parametrize("value", [math.nan, -0.1, 1.5, True, "1", None])
def test_an_invalid_score_names_the_item_and_column(cv, value):
    src = columns(binary_task("alpha", 3))
    src["claude-v2"][1] = value
    bad(cv, src, r"alpha\.1.*claude-v2|claude-v2.*alpha\.1", min_items=1)


@pytest.mark.parametrize("value", [math.nan, math.inf, -1e-9, False, "0.1", None])
def test_an_invalid_cost_names_the_item_and_column(cv, value):
    src = columns(binary_task("alpha", 3))
    src["meta/llama-2-70b-chat|total_cost"][2] = value
    bad(cv, src, r"alpha\.2.*llama|llama.*alpha\.2", min_items=1)


def test_structural_errors(cv):
    src = columns(binary_task("alpha", 3))
    src["claude-v2"].append(1.0)
    bad(cv, src, "length", min_items=1)
    src = columns(binary_task("alpha", 3))
    src["sample_id"][2] = "alpha.0"
    bad(cv, src, r"alpha\.0", min_items=1)
    for key, value in (("sample_id", ""), ("sample_id", 7), ("eval_name", ""), ("eval_name", None)):
        src = columns(binary_task("alpha", 3))
        src[key][0] = value
        bad(cv, src, key, min_items=1)
    src = columns(binary_task("alpha", 3))
    src["mystery-model"] = src.pop("claude-v2")
    src["mystery-model|total_cost"] = src.pop("claude-v2|total_cost")
    bad(cv, src, "mystery-model", min_items=1)
    src = columns(binary_task("alpha", 3))
    src["anthropic/claude-v2"] = list(src["claude-v2"])
    src["anthropic/claude-v2|total_cost"] = list(src["claude-v2|total_cost"])
    bad(cv, src, "anthropic/claude-v2", min_items=1)


@pytest.mark.parametrize("kw", [{"pass_score": 0}, {"pass_score": 1.01}, {"pass_score": math.nan},
                                {"pass_score": True}, {"pass_score": "0.5"}, {"min_items": 0},
                                {"min_items": True}, {"min_items": 2.0}])
def test_invalid_options(cv, kw):
    bad(cv, columns(binary_task("alpha", 3)), "pass_score|min_items", **kw)


def test_output_feeds_the_evaluator(cv):
    rows, _ = cv.convert(columns(binary_task("alpha", 120)))
    outcomes = outcomes_from_rows(json.loads(json.dumps(r)) for r in rows)
    result = evaluate(outcomes, bars=[0.9], seeds=[0, 1])
    assert result["tasks"] == {"alpha": {"items": 120, "models": ["anthropic/claude-v2",
                                                                   "meta/llama-2-70b-chat"]}}
    assert {c["models"]["routed"] for c in result["cells"]} == {"anthropic/claude-v2"}


def test_write_jsonl_round_trips(cv, tmp_path):
    rows, _ = cv.convert(columns(binary_task("alpha", 3)), min_items=1)
    out = tmp_path / "m.jsonl"
    cv.write_jsonl(rows, out)
    text = out.read_text(encoding="utf-8")
    assert text.endswith("\n") and [json.loads(line) for line in text.splitlines()] == rows


# pandas frames -------------------------------------------------------------

def tiny_frame(pd):
    src = columns(binary_task("alpha", 3))
    frame = {"sample_id": src["sample_id"], "prompt": ["p0", "p1", "p2"],
             "eval_name": src["eval_name"]}
    for m in ("claude-v2", "meta/llama-2-70b-chat"):
        frame[m] = src[m]
        frame[m + "|model_response"] = ["r", "r", "r"]
        frame[m + "|total_cost"] = src[m + "|total_cost"]
    frame["oracle_model_to_route_to"] = ["claude-v2"] * 3
    return pd.DataFrame(frame), src


def test_frame_columns_reads_only_ids_scores_and_costs(cv):
    pd = pytest.importorskip("pandas")
    frame, src = tiny_frame(pd)
    got = cv.frame_columns(frame)
    assert got == src and all(type(v) is list for v in got.values())
    assert cv.convert(got, min_items=1) == cv.convert(src, min_items=1)


def test_frame_columns_structural_errors(cv):
    pd = pytest.importorskip("pandas")
    frame, _ = tiny_frame(pd)
    for drop, match in (("sample_id", "sample_id"), ("eval_name", "eval_name"),
                        ("claude-v2|total_cost", "claude-v2")):
        with pytest.raises(ValueError, match=match):
            cv.frame_columns(frame.drop(columns=[drop]))
    with pytest.raises(ValueError, match="model"):
        cv.frame_columns(frame[["sample_id", "prompt", "eval_name", "oracle_model_to_route_to"]])


# CLI -----------------------------------------------------------------------------

@pytest.mark.parametrize("args", [["--out", "m.jsonl", "--pass-score", "0"],
                                  ["--out", "m.jsonl", "--pass-score", "nan"],
                                  ["--out", "m.jsonl", "--min-items", "0"],
                                  ["--out", "m.jsonl", "--min-items", "x"], []])
def test_cli_bad_options_exit_2_with_one_error_line(cv, args, tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)

    def no_network(*a, **k):
        raise AssertionError("options are checked before any download")
    monkeypatch.setattr(cv.urllib.request, "urlopen", no_network)
    assert cv.main(args) == 2
    captured = capsys.readouterr()
    err = captured.err.strip().splitlines()
    assert len(err) == 1 and err[0].startswith("error:") and captured.out == ""
    assert not (tmp_path / "m.jsonl").exists()


def pinned_to(cv, monkeypatch, blob):
    monkeypatch.setattr(cv, "SIZE", len(blob))
    monkeypatch.setattr(cv, "SHA256", hashlib.sha256(blob).hexdigest())


@pytest.mark.parametrize("blob", [b"", pickle.dumps(slice(1, 2), protocol=5),
                                  pickle.dumps([1, 2], protocol=5),
                                  b"\x80\x04cbuiltins\nslice\n(K\x01K\x02K\x03K\x04tR."],
                         ids=["empty", "slice", "list", "bad-arguments"])
def test_cli_a_verified_file_that_is_not_a_frame_exits_2(cv, blob, tmp_path, capsys, monkeypatch):
    pinned_to(cv, monkeypatch, blob)
    (tmp_path / cv.FILENAME).write_bytes(blob)
    out = tmp_path / "m.jsonl"
    assert cv.main(["--out", str(out), "--cache", str(tmp_path)]) == 2
    captured = capsys.readouterr()
    err = captured.err.strip().splitlines()
    assert len(err) == 1 and err[0].startswith("error:") and captured.out == ""
    assert not out.exists() and not (tmp_path / "m.jsonl.part").exists()


def test_cli_a_failed_rename_leaves_no_part_file(cv, tmp_path, capsys, monkeypatch):
    out = tmp_path / "out-is-a-folder"

    def fetch(cache=None):
        # a folder there at the start is a bad option (12.14 v1.174, tests/test_evidence_out_option.py),
        # so it appears during the fetch, after the check, and the rename after the print fails
        out.mkdir()
        return tmp_path / "unused"

    monkeypatch.setattr(cv, "fetch", fetch)
    monkeypatch.setattr(cv, "load_frame", lambda path: "frame")
    monkeypatch.setattr(cv, "frame_columns", lambda frame: columns(binary_task("alpha", 3)))
    assert cv.main(["--out", str(out), "--min-items", "1"]) == 2
    captured = capsys.readouterr()
    _, report = cv.convert(columns(binary_task("alpha", 3)), min_items=1)
    # the report is printed before the rename (v1.94), so this is the one failure with it on stdout
    assert captured.out == json.dumps(report, indent=2) + "\n"
    assert len(captured.err.strip().splitlines()) == 1 and captured.err.startswith("error: ")
    assert out.is_dir() and not (tmp_path / "out-is-a-folder.part").exists()


def test_cli_success_writes_the_matrix_and_prints_the_report(cv, tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(cv, "fetch", lambda cache=None: tmp_path / "unused")
    monkeypatch.setattr(cv, "load_frame", lambda path: "frame")
    monkeypatch.setattr(cv, "frame_columns", lambda frame: columns(binary_task("alpha", 3)))
    out = tmp_path / "m.jsonl"
    assert cv.main(["--out", str(out), "--min-items", "1"]) == 0
    rows, report = cv.convert(columns(binary_task("alpha", 3)), min_items=1)
    assert capsys.readouterr().out == json.dumps(report, indent=2) + "\n"
    assert [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()] == rows
    assert not (tmp_path / "m.jsonl.part").exists()


class BrokenStdout:
    """A closed pipe: every write and flush raises."""

    def write(self, text):
        raise BrokenPipeError(32, "Broken pipe")

    def flush(self):
        raise BrokenPipeError(32, "Broken pipe")


class BufferedBrokenStdout(BrokenStdout):
    """A buffered closed pipe: the write is kept, so only the flush raises."""

    def write(self, text):
        return len(text)


@pytest.mark.parametrize("stdout", [BrokenStdout, BufferedBrokenStdout])
def test_cli_a_failed_stdout_is_one_error_line_and_leaves_out(cv, tmp_path, capsys, monkeypatch, stdout):
    monkeypatch.setattr(cv, "fetch", lambda cache=None: tmp_path / "unused")
    monkeypatch.setattr(cv, "load_frame", lambda path: "frame")
    monkeypatch.setattr(cv, "frame_columns", lambda frame: columns(binary_task("alpha", 3)))
    out = tmp_path / "m.jsonl"
    out.write_text("old\n")
    monkeypatch.setattr("sys.stdout", stdout())
    assert cv.main(["--out", str(out), "--min-items", "1"]) == 2
    err = capsys.readouterr().err
    assert len(err.splitlines()) == 1 and err.startswith("error: ")
    assert out.read_text() == "old\n"
    assert not (tmp_path / "m.jsonl.part").exists()


def test_cli_a_cached_file_that_fails_verify_exits_2_and_is_not_replaced(cv, tmp_path, capsys,
                                                                         monkeypatch):
    def no_network(*a, **k):
        raise AssertionError("a present file that fails verify is an error, not a re-download")
    monkeypatch.setattr(cv.urllib.request, "urlopen", no_network)
    (tmp_path / cv.FILENAME).write_bytes(b"not the pinned file")
    assert cv.main(["--out", str(tmp_path / "m.jsonl"), "--cache", str(tmp_path)]) == 2
    err = capsys.readouterr().err.strip().splitlines()
    assert len(err) == 1 and err[0].startswith("error:") and cv.FILENAME in err[0]
    assert not (tmp_path / "m.jsonl").exists()
    assert (tmp_path / cv.FILENAME).read_bytes() == b"not the pinned file"


# Optional check against the real pinned file (never runs in CI) ------------------

@pytest.mark.skipif(not os.environ.get("ROUTERBENCH_PKL"), reason="set ROUTERBENCH_PKL to the pinned file")
def test_the_pinned_file_converts(cv):
    pytest.importorskip("pandas")
    path = Path(os.environ["ROUTERBENCH_PKL"])
    cv.verify(path)
    frame = cv.load_frame(path)
    assert len(frame) == 36497 and frame["eval_name"].nunique() == 86
    rows, report = cv.convert(cv.frame_columns(frame))
    assert len(report["models"]) == 11 and report["rows"] == len(rows) == 311091
    assert len(report["kept"]) == 65 and sum(report["kept"].values()) == 28281
    assert report["dropped_graded"] == {"chinese_idioms": 15, "consensus_summary": 362,
                                        "grade-school-math": 7450, "mtbench": 41,
                                        "mtbench-math": 20, "mtbench-reference": 19}
    assert len(report["dropped_small"]) == 15
    assert max(report["dropped_small"].values()) < 100 <= min(report["kept"].values())
