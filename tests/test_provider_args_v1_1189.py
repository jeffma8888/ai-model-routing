"""DESIGN 6 v1.1189 (row PROV1, SCOUT iter 1070 probe): the provider constructors check their arguments.

To v1.1188 `OpenAICompatibleProvider(...)` checked its `base_url` alone and stored `api_key_env`, `model_map`,
`opener` and `clock` unchecked, and `FakeProvider(script)` stored its script unchecked, so a misbuilt provider failed
on each call: `api_key_env=5` with a bare `TypeError` from `os.environ.get`, `opener=5` with a `ProviderError` the
executor counts against the route, `FakeProvider(5)` with `TypeError: argument of type 'int' is not iterable`. From
v1.1189 each is refused when built with a `ValueError` naming the argument and a type, never a value. The code takes
model_routing/*.py to 15,543 lines, so README's package line says `about 16,000 lines` (5.2 v1.850, row L44).
"""

import functools
import hashlib
import inspect
import json
import types
from collections.abc import Mapping
from pathlib import Path

import pytest

from model_routing import providers
from model_routing.providers import Completion, FakeProvider, OpenAICompatibleProvider
from test_readme import package_lines
from test_readme_trim import PACKAGE_LINE_V1_1075, PACKAGE_LINE_V1_1189, README_SHA256_V1_1188, without_v1_1189

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
README = ROOT / "README.md"
END = "; earlier versions are in CHANGELOG.md)"
URL = "http://192.0.2.1/v1"
CLAUSE = ("v1.1189, spec, code and tests: `OpenAICompatibleProvider` refuses an `api_key_env`, `model_map`, `opener` "
          "or `clock` of the wrong type when it is built, naming the argument and a type and never a value, and "
          "`FakeProvider` a `script` that is no mapping of `str` to callables, where each failed on the first call "
          "(row PROV1)")
LINE = ("- v1.1189 (2027-01-01): spec, code and tests (6, 5.2, row PROV1, SCOUT iter 1070 probe). "
        "`OpenAICompatibleProvider(...)` refuses, with a `ValueError` naming the argument and a type and never a "
        "value, an `api_key_env` that is no `str`, a `model_map` that is not None and no mapping of non-empty `str` "
        "to non-empty `str`, an `opener` that is not None and not callable and a `clock` that is not callable, and "
        "`FakeProvider` a `script` that is no mapping of `str` to callables, when built. README's package line says "
        "`about 16,000 lines` (5.2 v1.850).")
KEY_ENV = "api_key_env must be a str naming an environment variable, got "
MAP_TYPE = "model_map must be None or a mapping of non-empty str to non-empty str, got "
MAP_ITEM = "model_map must map non-empty str to non-empty str, got "
SCRIPT_TYPE = "script must be a mapping of str to callables, got "
SCRIPT_ITEM = "script must map str to callables, got "
ADDED_V1_1189 = 44  # the lines v1.1189's code adds to model_routing/*.py, all in providers.py (513 to 557)


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _no_dash(text):
    return text.isascii() and "\u2013" not in text and "\u2014" not in text


def _ok(messages):
    return Completion("ok", 1, 1)


class _Response:
    def __init__(self):
        self.body = json.dumps({"choices": [{"message": {"content": "hi"}}],
                                "usage": {"prompt_tokens": 3, "completion_tokens": 2}}).encode("utf-8")

    def read(self):
        return self.body

    def close(self):
        pass


class _Opener:
    """A callable object, no function, that records each request."""

    def __init__(self):
        self.requests = []

    def __call__(self, request, timeout):
        self.requests.append(request)
        return _Response()


class _Map(Mapping):
    """A mapping stand-in written to `collections.abc.Mapping`, no dict."""

    def __init__(self, data):
        self._data = dict(data)

    def __getitem__(self, key):
        return self._data[key]

    def __iter__(self):
        return iter(self._data)

    def __len__(self):
        return len(self._data)


# --- OpenAICompatibleProvider -----------------------------------------------------------------------------------

REFUSED = [
    ({"api_key_env": 5}, KEY_ENV + "int"),
    ({"api_key_env": b"OPENAI_API_KEY"}, KEY_ENV + "bytes"),
    ({"api_key_env": None}, KEY_ENV + "NoneType"),
    ({"api_key_env": True}, KEY_ENV + "bool"),
    ({"model_map": {"fiction/cheap": 5}}, MAP_ITEM + "a value of type int"),
    ({"model_map": {5: "x"}}, MAP_ITEM + "a key of type int"),
    ({"model_map": {"": "x"}}, MAP_ITEM + "an empty key"),
    ({"model_map": {"fiction/cheap": ""}}, MAP_ITEM + "an empty value"),
    ({"model_map": {"fiction/cheap": None}}, MAP_ITEM + "a value of type NoneType"),
    ({"model_map": 5}, MAP_TYPE + "int"),
    ({"model_map": ["x"]}, MAP_TYPE + "list"),
    ({"model_map": [("fiction/cheap", "x")]}, MAP_TYPE + "list"),
    ({"model_map": "fiction/cheap"}, MAP_TYPE + "str"),
    ({"model_map": 0}, MAP_TYPE + "int"),
    ({"opener": 5}, "opener must be None or callable, got int"),
    ({"opener": "urlopen"}, "opener must be None or callable, got str"),
    ({"clock": 5}, "clock must be callable, got int"),
    ({"clock": None}, "clock must be callable, got NoneType"),
]


@pytest.mark.parametrize("kwargs, message", REFUSED, ids=[m for _, m in REFUSED])
def test_each_misbuilt_argument_is_refused_when_built(kwargs, message):
    with pytest.raises(ValueError) as caught:
        OpenAICompatibleProvider(URL, **kwargs)
    assert str(caught.value) == message


def test_no_message_echoes_the_value():
    fake_key = "fake_key_0123456789abcdef"
    cases = [{"api_key_env": fake_key.encode("utf-8")}, {"model_map": {"fiction/cheap": fake_key.encode("utf-8")}},
             {"model_map": {fake_key.encode("utf-8"): "x"}}, {"api_key_env": 98765432109876},
             {"model_map": {"fiction/cheap": 98765432109876}}, {"opener": fake_key}, {"clock": fake_key},
             {"model_map": [(fake_key, fake_key)]}]
    for kwargs in cases:
        with pytest.raises(ValueError) as caught:
            OpenAICompatibleProvider(URL, **kwargs)
        text = str(caught.value) + repr(caught.value)
        assert fake_key not in text and "98765432109876" not in text and "fiction/cheap" not in text, kwargs


@pytest.mark.parametrize("kwargs, message", [
    ({"api_key_env": 5, "model_map": 5, "opener": 5, "clock": 5}, KEY_ENV + "int"),
    ({"model_map": 5, "opener": 5, "clock": 5}, MAP_TYPE + "int"),
    ({"opener": 5, "clock": 5}, "opener must be None or callable, got int"),
    ({"model_map": {5: 6}}, MAP_ITEM + "a key of type int"),
    ({"model_map": {"a": "x", "b": 6, 7: "y"}}, MAP_ITEM + "a value of type int"),
    ({"model_map": {"a": "", 7: "y"}}, MAP_ITEM + "an empty value"),
], ids=["api_key_env-first", "model_map-second", "opener-third", "key-before-value", "iteration-order",
        "first-entry-first"])
def test_the_checks_come_in_the_signature_s_order(kwargs, message):
    with pytest.raises(ValueError) as caught:
        OpenAICompatibleProvider(URL, **kwargs)
    assert str(caught.value) == message


def test_base_url_is_checked_before_the_others():
    with pytest.raises(ValueError) as caught:
        OpenAICompatibleProvider("ftp://192.0.2.1", api_key_env=5, model_map=5, opener=5, clock=5)
    assert "api_key_env" not in str(caught.value) and "192.0.2.1" not in str(caught.value)


@pytest.mark.parametrize("model_map", [_Map({"fiction/cheap": "vendor-cheap"}),
                                       types.MappingProxyType({"fiction/cheap": "vendor-cheap"}),
                                       type("Sub", (dict,), {})({"fiction/cheap": "vendor-cheap"})],
                         ids=["abc-mapping", "mapping-proxy", "dict-subclass"])
def test_a_mapping_stand_in_and_a_callable_object_are_taken(model_map, monkeypatch):
    monkeypatch.setenv("AMR_TEST_KEY", "fake_key")
    opener = _Opener()
    provider = OpenAICompatibleProvider(URL, api_key_env="AMR_TEST_KEY", model_map=model_map, opener=opener,
                                        clock=functools.partial(float, 0))
    assert provider.model_map == {"fiction/cheap": "vendor-cheap"} and type(provider.model_map) is dict
    done = provider.complete("fiction/cheap", [{"role": "user", "content": "x"}], 5)
    assert (done.text, done.input_tokens, done.output_tokens) == ("hi", 3, 2)
    [request] = opener.requests
    assert json.loads(request.data)["model"] == "vendor-cheap"
    assert request.get_header("Authorization") == "Bearer fake_key"


def test_an_empty_api_key_env_is_a_variable_never_set_and_sends_no_key():
    opener = _Opener()
    provider = OpenAICompatibleProvider(URL, api_key_env="", model_map={}, opener=opener)
    provider.complete("fiction/cheap", [{"role": "user", "content": "x"}], 5)
    [request] = opener.requests
    assert request.get_header("Authorization") is None and json.loads(request.data)["model"] == "fiction/cheap"


def test_the_defaults_and_none_still_build():
    provider = OpenAICompatibleProvider(URL)
    assert provider.api_key_env == "OPENAI_API_KEY" and provider.model_map == {} and provider.opener is None
    assert OpenAICompatibleProvider(URL, model_map=None, opener=None).model_map == {}


# --- FakeProvider ----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("script, message", [
    (5, SCRIPT_TYPE + "int"),
    ([("fiction/cheap", _ok)], SCRIPT_TYPE + "list"),
    (None, SCRIPT_TYPE + "NoneType"),
    ({5: _ok}, SCRIPT_ITEM + "a key of type int"),
    ({"fiction/cheap": 5}, SCRIPT_ITEM + "a value of type int for model 'fiction/cheap'"),
    ({"fiction/cheap": _ok, "fiction/strong": None}, SCRIPT_ITEM + "a value of type NoneType for model "
                                                                   "'fiction/strong'"),
], ids=["int", "list-of-pairs", "none", "int-key", "int-value", "second-entry"])
def test_a_misbuilt_script_is_refused_when_the_fake_is_built(script, message):
    with pytest.raises(ValueError) as caught:
        FakeProvider(script)
    assert str(caught.value) == message


def test_a_script_stand_in_is_taken_and_kept_as_given():
    proxy = types.MappingProxyType({"fiction/cheap": functools.partial(_ok)})
    fake = FakeProvider(proxy)
    assert fake.script is proxy and fake.complete("fiction/cheap", [], 5).text == "ok"
    script = {}
    fake = FakeProvider(script)
    script["fiction/late"] = _ok  # an entry added once the fake is built is served, unchecked
    assert fake.script is script and fake.complete("fiction/late", [], 5).text == "ok"


# --- README's package line (5.2 v1.850, row L44) -------------------------------------------------------------------

def test_readme_s_package_line_says_about_16_000_lines_and_v1_1188_s_bytes_are_one_step_back():
    # the code took model_routing/*.py from 15,499 lines to 15,543, past the 15,500 that rounds to 15,000
    # (tests/test_health_readme.py)
    text = README.read_text(encoding="utf-8")
    from test_executor_count_index_v1_1190 import ADDED_V1_1190  # v1.1190 (row IDX1): 5 lines, all executor.py
    from test_pair_sum_index_v1_1191 import ADDED_V1_1191  # v1.1191 (row IDX2): 3 lines, all executor.py
    from test_model_id_v1_1193 import ADDED_V1_1193  # v1.1193 (row REG2): 20 lines, registry.py and router.py
    from test_exclude_padded_v1_1194 import ADDED_V1_1194  # v1.1194 (row EXCL2): 5 lines, all router.py
    from test_rate_limiter_key_v1_1195 import ADDED_V1_1195  # v1.1195 (row RL1): 4 lines, all budget.py
    from test_workflow_step_route_v1_1196 import ADDED_V1_1196  # v1.1196 (row WFSTEP1): 7 lines, all stats.py
    from test_promote_exclude_v1_1197 import ADDED_V1_1197  # v1.1197 (row PROMEX1): 2 lines, all cli.py
    from test_promote_combination_v1_1198 import ADDED_V1_1198  # v1.1198 (row PROMCOMB1): 5 lines, all cli.py
    from test_rate_limiter_model_v1_1199 import ADDED_V1_1199  # v1.1199 (row RL2): 5 lines, all budget.py
    from test_stats_model_keys_v1_1200 import ADDED_V1_1200  # v1.1200 (row STATSKEY1): 12 lines, all stats.py
    from test_session_route_v1_1201 import ADDED_V1_1201  # v1.1201 (row SESS4): 5 lines, all router.py
    from test_price_ceiling_v1_1202 import ADDED_V1_1202  # v1.1202 (row REG4): 16 lines, all registry.py
    from test_calibrate_row_keys_v1_1203 import ADDED_V1_1203  # v1.1203 (row CAL2): 8 lines, all stats.py
    from test_consensus_judges_v1_1204 import ADDED_V1_1204  # v1.1204 (row CL1): 8 lines, all stats.py
    assert package_lines(ROOT / "model_routing") - ADDED_V1_1190 - ADDED_V1_1191 - ADDED_V1_1193 - ADDED_V1_1194 - ADDED_V1_1195 - ADDED_V1_1196 - ADDED_V1_1197 - ADDED_V1_1198 - ADDED_V1_1199 - ADDED_V1_1200 - ADDED_V1_1201 - ADDED_V1_1202 - ADDED_V1_1203 - ADDED_V1_1204 == 15_499 + ADDED_V1_1189 == 15_543  # from v1.1190 (row IDX1), v1.1191 (row IDX2), v1.1193 (row REG2), v1.1194 (row EXCL2), v1.1195 (row RL1), v1.1196 (row WFSTEP1), v1.1197 (row PROMEX1), v1.1198 (row PROMCOMB1), v1.1199 (row RL2), v1.1200 (row STATSKEY1), v1.1201 (row SESS4), v1.1202 (row REG4), v1.1203 (row CAL2) and v1.1204 (row CL1), the count less their lines (row L44)
    assert (ROOT / "model_routing" / "providers.py").read_bytes().count(b"\n") == 513 + ADDED_V1_1189
    assert PACKAGE_LINE_V1_1189 == "- Python 3.10+, standard library only, about 16,000 lines you can read in an afternoon\n"
    assert text.split("\n")[4] + "\n" == PACKAGE_LINE_V1_1189 and PACKAGE_LINE_V1_1075 not in text
    back = without_v1_1189(text)
    assert back.split("\n")[4] + "\n" == PACKAGE_LINE_V1_1075 and PACKAGE_LINE_V1_1189 not in back
    assert hashlib.sha256(back.encode("utf-8")).hexdigest() == README_SHA256_V1_1188
    assert without_v1_1189(back) == back


# --- docs -------------------------------------------------------------------------------------------------------

def test_the_docstrings_say_so():
    doc = " ".join(OpenAICompatibleProvider.__doc__.split())
    assert doc.count("After ``base_url``, the constructor refuses with ``ValueError``, naming the argument and a type "
                     "and never a value, an ``api_key_env`` that is no ``str`` (an empty one names a variable never "
                     "set), a ``model_map`` that is not None and no mapping of non-empty ``str`` to non-empty "
                     "``str``, an ``opener`` that is not None and not callable, and a ``clock`` that is not callable "
                     "(DESIGN 6 v1.1189).") == 1
    doc = " ".join(FakeProvider.__doc__.split())
    assert doc.count("A ``script`` that is no mapping of ``str`` to callables raises ``ValueError`` when the fake is "
                     "built, naming the type it holds; the script is kept as given, so an entry added to it later is "
                     "not checked (DESIGN 6 v1.1189).") == 1
    assert "(DESIGN 6 v1.1189)" in providers._check_arguments.__doc__
    assert "(DESIGN 6 v1.1189)" in providers._check_script.__doc__
    for name in ("_check_arguments", "_check_script"):
        assert all(len(x) <= 120 for x in inspect.getsource(getattr(providers, name)).split("\n"))


def _block():
    lines = _lines()
    [at] = [i for i, x in enumerate(lines) if x.startswith("- v1.1189 ")]
    end = at + 1
    while lines[end].startswith("  - "):
        end += 1
    return lines, at, lines[at:end]


def test_the_block_stands_after_v1_1184_s_and_states_the_rule():
    lines, at, block = _block()
    assert block[0].startswith("- v1.1189 the provider constructors' arguments checked (row PROV1, SCOUT iter 1070 "
                               "probe; 6 v1.1, v1.879 and v1.881): to v1.1188 ")
    assert lines[at + len(block)].startswith("- v1.882 a body cut short ")
    before = [i for i in range(at) if lines[i].startswith("- ")][-1]
    assert lines[before].startswith("- v1.1184 the evidence scripts' ")
    assert [x.split(":")[0] for x in block[1:]] == ["  - Rule", "  - Stand-ins and the empty name",
                                                    "  - Not in this version", "  - No major version",
                                                    "  - Tests (tests/test_provider_args_v1_1189.py)"]
    text = "\n".join(block)
    for words in ("`api_key_env must be a str naming an environment variable, got <type>`",
                  "`model_map must be None or a mapping of non-empty str to non-empty str, got <type>`",
                  "`model_map must map non-empty str to non-empty str, got a key of type <type>`",
                  "`got a value of type <type>`", "`got an empty key` or `got an empty value`",
                  "`opener must be None or callable, got <type>`", "`clock must be callable, got <type>`",
                  "`script must be a mapping of str to callables, got <type>`",
                  "`script must map str to callables, got a key of type <type>`",
                  "`script must map str to callables, got a value of type <type> for model <model>`",
                  "An empty `api_key_env` is taken as a variable that is never set",
                  "a list of pairs, which `dict(...)` took to v1.1188, is refused",
                  "15,499 lines to 15,543", "`about 16,000 lines` (5.2 v1.850)",
                  "each reading the count less v1.1189's 44 (`ADDED_V1_1189`, all in providers.py)"):
        assert text.count(words) == 1, words
    assert all(_no_dash(x) and len(x.encode("utf-8")) <= 6000 for x in block)


def test_the_changelog_holds_v1_1189_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1189_and_the_status_line_leads_with_it until v1.1190 (row IDX1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1189_and_its_clause_comes_second_in_the_status_line until v1.1193 (row REG2),
    # whose clause made v1.1189's the line's last, and
    # test_the_changelog_holds_v1_1189_and_its_clause_ends_the_status_line until v1.1194 (row EXCL2),
    # whose clause pushed v1.1189's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-16] == LINE
    assert line[-17].startswith("- v1.1188 (2027-01-01): ")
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
    assert sum(x.startswith("- v1.1189 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row IDX1); v1.1189, " not in status and CLAUSE not in status  # from v1.1194 (row EXCL2), whose clause pushed v1.1189's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row RW3)" not in status and "; v1.1184, " not in status  # from v1.1204 (row CL1)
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
