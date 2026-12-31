"""Row RW1: no test file leaves a fake `urllib.error.HTTPError` open for the garbage collector to close.

On Python 3.14 an `HTTPError` freed before its `close()` warns `ResourceWarning: Implicitly cleaning up <HTTPError
...>`, from the `tempfile` wrapper urllib's responses are built on; 3.10 to 3.13 give no such warning. One held in a
reference cycle, as `pytest.raises` holds the `HTTPError` a `fetch` raised its `OSError` from, is freed by a later
collection, inside whatever test runs then: twice in the moved-z gate's 3.14 run two such warnings fell inside the
warnings record of tests/test_monitor_torn_line.py, which counts one. So here each test file that builds an
`HTTPError` runs in a pytest of its own on the running interpreter, with that warning an error and a `gc.collect()`
after each test, and a fake left open fails the test that made it. The evidence-fetch tests build their fakes closed,
since `fetch` reads no error body. The provider tests' errors are caught by `OpenAICompatibleProvider.complete`,
which read the body and left the error to the collector until v1.1152 (DESIGN 6, row RW2) made it close the error
once read, so `LIBRARY_LEAKS`, the files the run had to find a leak in, is empty and every file must pass the run.
"""

import ast
import gc
import json
import os
import subprocess
import sys
import urllib.error
import warnings
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests"
LEFT_OPEN = "Implicitly cleaning up <HTTPError"
# the files whose `HTTPError`s `OpenAICompatibleProvider.complete` catches, reads and, from v1.1152, closes
PROVIDER_FAKES = (
    "test_provider_case_redaction.py", "test_provider_error_closed_restated_v1_1153.py",
    "test_provider_error_closed_v1_1152.py", "test_provider_error_reads_v1_1154.py", "test_provider_retry_after.py",
    "test_provider_time_left.py", "test_providers.py", "test_readme_redaction_v1_889.py",
    "test_redaction_case_limit_v1_890.py", "test_redaction_case_limit_v1_891.py")
# the files whose `HTTPError`s the library read and did not close, each pinned to leak (review iter-1147 nit 2):
# the seven provider-side files of PROVIDER_FAKES but v1.1152's until DESIGN 6 v1.1152 (row RW2) emptied it
LIBRARY_LEAKS = ()
# the files whose `fetch` fakes are built closed (row RW1), and from v1.1184 (DESIGN 6, row RW3) the one whose
# fakes are built open for the evidence scripts' `fetch` to close, so this run fails it should a script leave one
FETCH_FAKES = (
    "test_evidence_fetch_error_closed_v1_1184.py",
    "test_ledger_refused_attempts_v1_1147.py", "test_livecodebench_fetch_wait_v1_1107.py",
    "test_livecodebench_refused_attempts_v1_1142.py", "test_livecodebench_short_body_v1_1148.py",
    "test_livecodebench_wait_floor_v1_1116.py", "test_tau2_fetch_wait_v1_1129.py",
    "test_tau2_refusal_backoff_v1_1130.py", "test_tau2_refused_attempts_v1_1141.py")
# the files that name `HTTPError` in a string or a comment alone, which `builders()` leaves out
NAMES_ONLY = ("test_monitor_torn_line.py", "test_provider_chunked_reads.py")
PLUGIN = '''
import gc
import json
import os

import pytest

FOUND = []


@pytest.fixture(autouse=True)
def collected_after_each_test():
    # a fixture, so the collection runs as the test is torn down and before pytest reads its unraisable exceptions
    yield
    gc.collect()


def pytest_runtest_logreport(report):
    if report.failed:
        FOUND.append([report.nodeid, report.when, str(report.longrepr)])


def pytest_sessionfinish(session, exitstatus):
    with open(os.environ["HTTP_ERROR_FAKES_REPORT"], "w", encoding="utf-8") as out:
        json.dump(FOUND, out)
'''
CONTROL = '''
import urllib.error

import pytest


def fake():
    return urllib.error.HTTPError("https://example.invalid/x", 503, "Backend.max_conn reached", None, None)


def raises(error):
    raise error


def test_left_open_in_a_cycle():
    with pytest.raises(urllib.error.HTTPError) as caught:
        raises(fake())
    assert caught.value.code == 503


def test_left_open_and_freed_at_once():
    fake()


def test_closed():
    error = fake()
    error.close()
    with pytest.raises(urllib.error.HTTPError) as caught:
        raises(error)
    assert caught.value.code == 503
'''


def builders():
    """The test files that call `HTTPError(...)`, by its name or as an attribute, in name order; never this one."""
    found = []
    for path in sorted(TESTS.glob("test_*.py")):
        if path.name == Path(__file__).name:
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call):
                func = node.func
                if (func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", None)) == "HTTPError":
                    found.append(path)
                    break
    return found


def warns_when_freed_open():
    """Whether this interpreter warns when it frees an `HTTPError` that was never closed (3.14 does)."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        error = urllib.error.HTTPError("https://example.invalid/x", 503, "probe", None, None)
        del error
        gc.collect()
    return any(issubclass(w.category, ResourceWarning) and LEFT_OPEN in str(w.message) for w in caught)


def run(paths, tmp_path, name, rootdir=ROOT, inifile=None):
    """Run ``paths`` in a pytest of their own, an open `HTTPError` an error; return the run and its failed reports."""
    plugins = tmp_path / "plugins"
    plugins.mkdir(exist_ok=True)
    (plugins / "closed_fakes.py").write_text(PLUGIN, encoding="utf-8")
    report = tmp_path / f"{name}.json"
    env = dict(os.environ)
    env.pop("PYTEST_ADDOPTS", None)  # a caller's -x or --basetemp would change the child's run
    env["PYTHONPATH"] = os.pathsep.join([str(plugins)] + ([env["PYTHONPATH"]] if env.get("PYTHONPATH") else []))
    env["HTTP_ERROR_FAKES_REPORT"] = str(report)
    argv = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
            "-c", str(inifile or ROOT / "pyproject.toml"), "--rootdir", str(rootdir),
            "--basetemp", str(tmp_path / f"{name}-tmp"), "-p", "closed_fakes",
            "-W", "error::ResourceWarning", "-W", "error::pytest.PytestUnraisableExceptionWarning"]
    done = subprocess.run(argv + [str(path) for path in paths], cwd=rootdir, env=env, capture_output=True,
                          text=True, timeout=600)
    assert report.exists(), done.stdout[-3000:] + done.stderr[-3000:]
    return done, json.loads(report.read_text(encoding="utf-8"))


def test_the_files_run_are_the_two_lists():
    # review iter-1147 should-fix 1: the scan equals the two lists, so a new builder is listed as one or the other
    names = [path.name for path in builders()]
    assert sorted(names) == sorted(PROVIDER_FAKES + FETCH_FAKES)  # LIBRARY_LEAKS until v1.1152 (row RW2)
    assert not set(PROVIDER_FAKES) & set(FETCH_FAKES) and set(LIBRARY_LEAKS) <= set(PROVIDER_FAKES)
    assert Path(__file__).name not in names


def test_a_file_that_names_http_error_and_builds_none_by_a_call_is_one_of_names_only():
    # review iter-1147 should-fix 1: one that builds it another way (an alias, `getattr`) fails here, as
    # tests/test_moved_z_gate.py fails a file that names a hash module and is no gate file
    names = {path.name for path in builders()}
    for path in sorted(TESTS.glob("test_*.py")):
        if path.name != Path(__file__).name and "HTTPError" in path.read_text(encoding="utf-8"):
            assert path.name in names or path.name in NAMES_ONLY, path.name
    for name in NAMES_ONLY:
        assert name not in names and "HTTPError" in (TESTS / name).read_text(encoding="utf-8"), name


def test_the_guard_fails_a_fake_left_open_and_passes_one_closed(tmp_path):
    if not warns_when_freed_open():
        pytest.skip("this interpreter gives no ResourceWarning for an HTTPError freed open (3.14 does)")
    control = tmp_path / "control"
    control.mkdir()
    (control / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    (control / "test_control.py").write_text(CONTROL, encoding="utf-8")
    done, failed = run([control / "test_control.py"], tmp_path, "control", rootdir=control,
                       inifile=control / "pytest.ini")
    assert done.returncode == 1, done.stdout[-3000:]
    assert all(LEFT_OPEN in longrepr for _, _, longrepr in failed), failed
    assert sorted({nodeid.split("::")[-1] for nodeid, _, _ in failed}) == [
        "test_left_open_and_freed_at_once", "test_left_open_in_a_cycle"]


def test_no_test_file_leaves_a_fake_http_error_open(tmp_path):
    # named ..._but_the_library_s until review iter-1147 nit 1, and ..._but_the_library_leak_files until v1.1152
    # (row RW2), whose library closes each error it reads, so no file is left out
    if not warns_when_freed_open():
        pytest.skip("this interpreter gives no ResourceWarning for an HTTPError freed open (3.14 does)")
    done, failed = run(builders(), tmp_path, "builders")
    other = [(nodeid, when) for nodeid, when, longrepr in failed if LEFT_OPEN not in longrepr]
    assert other == [], done.stdout[-3000:]
    leaking = sorted({Path(nodeid.split("::")[0]).name for nodeid, _, _ in failed})
    assert leaking == sorted(LIBRARY_LEAKS) == [], leaking
    assert done.returncode == (1 if LIBRARY_LEAKS else 0), done.stdout[-3000:]
    assert " passed" in done.stdout.splitlines()[-1], done.stdout[-3000:]
