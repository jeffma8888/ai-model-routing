"""DESIGN 4.3 v1.593 (row CI32): one hash for every pinned decision.

`z` can differ in its last bit by platform (4.3 v1.592), so a bound at 1 or more successes can
too, and a pin of its exact bytes holds on one platform and fails on another. Every test that
hashes a JSON value in one expression does it through tests/decision_hash.py, which rounds the
bounds first; a site that hashes a value holding no bound, or the exact bytes on purpose, is
listed in ``NO_BOUND`` with what it hashes. v1.713 (row CI34): a value hashed in two steps, its
JSON bound to a name or returned by a function of the same file and then hashed, is found too
(``two_step_hash_sites``), with its own list ``TWO_STEP_NO_BOUND``. Not found: a hash object's
``.update(`` and the text a command prints; v1.714 (row CI35) put the two pins of `select`'s printed
output whose --json outputs print a bound's every digit through the helper by hand.
"""

import ast
import hashlib
import json
import re
from pathlib import Path

import pytest

import model_routing.stats as stats_module
from decision_hash import BOUND_DIGITS, BOUND_KEYS, PLATFORM_Z, FixedZ, decision_sha256, neutral
from model_routing import wilson_lower_bound

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests"
JSON_HASH = re.compile(r"sha256\(\s*json\.dumps\(")
NO_BOUND = {
    ("test_calibrate_changed_v1_1006.py",
     'return hashlib.sha256(json.dumps([task, model, item, rerun]).encode("ascii")).hexdigest()[:16]'):
        "a result row's task, model, item and rerun, the 4.3 v1.1006 key of the row, which holds no bound",
    ("test_calibrate_item_values_v1_1011.py",
     'return hashlib.sha256(json.dumps([task, model, item, rerun], sort_keys=sort).encode("ascii")).hexdigest()[:16]'):
        "a result row's task, model, item and rerun, the 4.3 v1.1011 key of the row, which holds no bound",
    ("test_calibrate_outcomes.py",
     'keys = sorted(hashlib.sha256(json.dumps([row["task"], row["model"], row["item"], row.get("rerun", 0)])'):
        "each results row's task, model, item and rerun, the 4.3 v1.1006 keys a pinned stats file holds, no bound",
    ("test_cache_cascades.py",
     "exact.add(hashlib.sha256(json.dumps(decisions, sort_keys=True).encode()).hexdigest())"):
        "the exact bytes, to show that they differ under the two values of `z`",
    ("test_delegation_observed_point.py",
     'assert sha256(json.dumps(kept, sort_keys=True).encode("utf-8")) == ROWS_0_1_SHA256'):
        "summary rows read from a committed results file, not computed by the test",
    ("test_evidence_results.py",
     'digest = hashlib.sha256(json.dumps(items, sort_keys=True).encode("utf-8")).hexdigest()'):
        "each task's item count, integers",
    ("test_evidence_llmrouterbench.py",
     'assert one["query"] == hashlib.sha256(json.dumps("q1", ensure_ascii=False, '
     'sort_keys=True).encode()).hexdigest()'):
        "the converter's query ID, a hash of the query text",
}


def json_hash_sites(directory=TESTS):
    """(file name, the stripped line where it starts) for each one-expression JSON hash, outside
    the helper and this file, whose own sites hash on purpose or are strings."""
    sites = []
    for path in sorted(directory.glob("*.py")):
        if path.name in ("decision_hash.py", Path(__file__).name):
            continue
        text = path.read_text(encoding="utf-8")
        lines = text.splitlines()
        for match in JSON_HASH.finditer(text):
            sites.append((path.name, lines[text.count("\n", 0, match.start())].strip()))
    return sites


# v1.713 (row CI34): two-step sites that hold no bound, with how many times the line is in its file and
# what it hashes
FIXTURE_BODY = "the bytes of a fixture file the test writes, so the converter's size and sha256 pins match"
TWO_STEP_NO_BOUND = {
    ("test_evidence_livecodebench.py",
     'monkeypatch.setattr(cv, "FILES", dict(cv.FILES, **{"O3 (High)/S.json": (len(bad), '
     'hashlib.sha256(bad).hexdigest())}))'): (2, FIXTURE_BODY),
    ("test_evidence_routerbench_rate_limits.py",
     'assert hashlib.sha256(text.encode("utf-8")).hexdigest() == V1_843_SHA256'):
        (1, "rate-limits.json's seed-0 part as the script writes it: counts, shares, costs, peaks and limits (v1.845)"),
    ("test_evidence_tau2_calls.py",
     'assert hashlib.sha256(plain).hexdigest() == '
     '"db5ef48f498c5924c13d14718e74f525ef9fa292114eb008d9a51b4b9623c53f"'):
        (1, "the converter's rows on its fixture less their call lists: names and token counts"),
    ("test_evidence_trail.py",
     'monkeypatch.setattr(tr, "FILES", dict(tr.FILES, **{name: (len(bad), hashlib.sha256(bad).hexdigest())}))'):
        (2, FIXTURE_BODY),
    ("test_research_registry_pair.py",
     'pins = {**rp.FILES, rp.TRAIN: (len(blobs[rp.TRAIN]), hashlib.sha256(blobs[rp.TRAIN]).hexdigest())}'):
        (1, FIXTURE_BODY),
}


def _is_json_dumps(node):
    return (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "dumps"
            and isinstance(node.func.value, ast.Name) and node.func.value.id == "json")


def _is_sha256_call(node):
    func = getattr(node, "func", None)
    return isinstance(node, ast.Call) and node.args and (
        (isinstance(func, ast.Name) and func.id == "sha256")
        or (isinstance(func, ast.Attribute) and func.attr == "sha256"))


def _own_nodes(scope):
    """The nodes of ``scope``'s body, not those of a function defined inside it."""
    stack = list(scope.body)
    while stack:
        node = stack.pop()
        yield node
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            stack.extend(ast.iter_child_nodes(node))


# calls whose result carries the text of an argument or of the value they are called on
CARRY_METHODS = frozenset({"encode", "join", "format"})
CARRY_FUNCTIONS = frozenset({"str", "bytes", "list", "tuple", "sorted"})
# calls that put an argument's value into the list or set they are called on
STORE_METHODS = frozenset({"append", "extend", "add", "insert"})


def _holds_json(node, functions, names):
    """Whether ``node``'s value carries JSON text: a `json.dumps(` call, a call to one of ``functions``
    or one of ``names``, through joins, encodes, f-strings, sums, containers and subscripts only."""
    def holds(sub):
        return _holds_json(sub, functions, names)
    if isinstance(node, ast.Name):
        return node.id in names
    if isinstance(node, ast.Call):
        func = node.func
        if _is_json_dumps(node) or (isinstance(func, ast.Name) and func.id in functions):
            return True
        parts = [*node.args, *(keyword.value for keyword in node.keywords)]
        if isinstance(func, ast.Attribute) and func.attr in CARRY_METHODS:
            return holds(func.value) or any(map(holds, parts))
        return isinstance(func, ast.Name) and func.id in CARRY_FUNCTIONS and any(map(holds, parts))
    if isinstance(node, ast.JoinedStr):
        return any(holds(part.value) for part in node.values if isinstance(part, ast.FormattedValue))
    if isinstance(node, ast.BinOp):
        return holds(node.left) or holds(node.right)
    if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        return any(map(holds, node.elts))
    if isinstance(node, (ast.ListComp, ast.SetComp, ast.GeneratorExp)):
        return holds(node.elt) or any(holds(generator.iter) for generator in node.generators)
    if isinstance(node, (ast.Subscript, ast.Starred)):
        return holds(node.value)
    if isinstance(node, ast.IfExp):
        return holds(node.body) or holds(node.orelse)
    return False


def _target_names(target):
    """The names an assignment to ``target`` binds or changes: ``a``, each of ``a, b``, and ``a`` of
    ``a[k]`` or ``a.k``, never a name inside a subscript."""
    if isinstance(target, ast.Name):
        return [target.id]
    if isinstance(target, (ast.Tuple, ast.List)):
        return [name for element in target.elts for name in _target_names(element)]
    if isinstance(target, (ast.Subscript, ast.Attribute, ast.Starred)):
        return _target_names(target.value)
    return []


def _json_names(scope, functions, outer=frozenset()):
    """The names ``scope`` binds to a value that carries JSON text: by assignment, by a loop over one,
    or by storing one into the name (``out.append(json.dumps(x))``), to a fixed point, starting from
    ``outer``, the names of enclosing scopes it can read."""
    nodes = list(_own_nodes(scope))
    names = set(outer)
    while True:
        found = set(names)
        for node in nodes:
            bound = []
            if isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign, ast.NamedExpr)):
                if node.value is not None and _holds_json(node.value, functions, names):
                    bound = node.targets if isinstance(node, ast.Assign) else [node.target]
            elif isinstance(node, (ast.For, ast.AsyncFor)) and _holds_json(node.iter, functions, names):
                bound = [node.target]
            elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                  and node.func.attr in STORE_METHODS and isinstance(node.func.value, ast.Name)
                  and any(_holds_json(arg, functions, names) for arg in node.args)):
                bound = [node.func.value]
            found.update(name for target in bound for name in _target_names(target))
        if found == names:
            return names
        names = found


def _bound_here(target):
    """The names an assignment to ``target`` binds in its scope: ``a`` and each of ``a, b``, not ``a[k]``."""
    if isinstance(target, ast.Name):
        return [target.id]
    if isinstance(target, (ast.Tuple, ast.List)):
        return [name for element in target.elts for name in _bound_here(element)]
    if isinstance(target, ast.Starred):
        return _bound_here(target.value)
    return []


def _locals(scope):
    """The names a function binds itself, its arguments included, less those it declares global or
    nonlocal: a name of an enclosing scope they shadow (review iter-576 must-fix 1)."""
    arguments = scope.args
    names = {arg.arg for arg in [*arguments.posonlyargs, *arguments.args, *arguments.kwonlyargs,
                                 *filter(None, (arguments.vararg, arguments.kwarg))]}
    declared = set()
    for node in _own_nodes(scope):
        if isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign, ast.NamedExpr)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            names.update(name for target in targets for name in _bound_here(target))
        elif isinstance(node, (ast.For, ast.AsyncFor)):
            names.update(_bound_here(node.target))
        elif isinstance(node, ast.withitem) and node.optional_vars is not None:
            names.update(_bound_here(node.optional_vars))
        elif isinstance(node, ast.ExceptHandler) and node.name:
            names.add(node.name)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            names.update((alias.asname or alias.name).split(".")[0] for alias in node.names)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            declared.update(node.names)
    return names - declared


def _scopes(tree):
    """[(scope, its enclosing scope or None)] for the module and each function, enclosing scopes first."""
    scopes = [(tree, None)]
    for scope, _ in scopes:
        scopes.extend((node, scope) for node in _own_nodes(scope)
                      if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)))
    return scopes


def two_step_hash_sites(directory=TESTS):
    """(file name, the stripped line where it starts), in file and line order, for each `sha256(` call
    outside the helper and this file whose argument does not start with `json.dumps(` (``json_hash_sites``
    finds those) but carries JSON text: a name it can read, bound in its scope or an enclosing one to such
    a value, or a call to the function of the same file its name resolves to there, which returns one.
    Names and functions resolve lexically, the innermost binding first (review iter-576 must-fix 1 and
    should-fix 2)."""
    sites = []
    for path in sorted(directory.glob("*.py")):
        if path.name in ("decision_hash.py", Path(__file__).name):
            continue
        text = path.read_text(encoding="utf-8")
        if "sha256(" not in text or "json.dumps(" not in text:
            continue  # no hash, or no JSON to carry into one
        lines = text.splitlines()
        tree = ast.parse(text)
        scopes = _scopes(tree)
        shadowed = {scope: _locals(scope) for scope, parent in scopes if parent is not None}
        defs = {}  # scope -> {name: the function definition that name resolves to there}
        for scope, parent in scopes:
            defs[scope] = {**(defs[parent] if parent is not None else {}),
                           **{node.name: node for node in _own_nodes(scope)
                              if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}}
        json_defs, names = set(), {}
        while True:
            before = (len(json_defs), {scope: len(found) for scope, found in names.items()})
            for scope, parent in scopes:
                functions = {name for name, node in defs[scope].items() if node in json_defs}
                outer = names.get(parent, set()) - shadowed[scope] if parent is not None else set()
                names[scope] = _json_names(scope, functions, outer)
                if parent is not None and any(
                        isinstance(node, ast.Return) and node.value is not None
                        and _holds_json(node.value, functions, names[scope]) for node in _own_nodes(scope)):
                    json_defs.add(scope)
            if (len(json_defs), {scope: len(found) for scope, found in names.items()}) == before:
                break
        for scope, _ in scopes:
            functions = {name for name, node in defs[scope].items() if node in json_defs}
            for node in _own_nodes(scope):
                if (_is_sha256_call(node)
                        and not ast.get_source_segment(text, node.args[0]).startswith("json.dumps(")
                        and _holds_json(node.args[0], functions, names[scope])):
                    sites.append((path.name, node.lineno, lines[node.lineno - 1].strip()))
    return [(name, line) for name, _, line in sorted(sites)]


def test_every_json_hash_in_the_tests_goes_through_the_helper_or_holds_no_bound():
    assert [site for site in json_hash_sites() if site not in NO_BOUND] == []


def test_each_listed_site_is_still_there_once():
    sites = json_hash_sites()
    assert {site: sites.count(site) for site in NO_BOUND} == dict.fromkeys(NO_BOUND, 1)


@pytest.fixture(scope="module")
def tests_two_step_sites():
    """`two_step_hash_sites()` over the tests directory, scanned once for the two tests that read it: each
    scan takes about 2 s, and the moved-z gate reruns this file too (row T78)."""
    return tuple(two_step_hash_sites())


def test_every_two_step_json_hash_goes_through_the_helper_or_holds_no_bound(tests_two_step_sites):
    assert [site for site in tests_two_step_sites if site not in TWO_STEP_NO_BOUND] == []


def test_each_listed_two_step_site_is_still_there_as_often(tests_two_step_sites):
    sites = tests_two_step_sites
    assert {site: sites.count(site) for site in TWO_STEP_NO_BOUND} == {
        site: count for site, (count, _) in TWO_STEP_NO_BOUND.items()}


def test_a_two_step_pin_without_the_helper_is_found(tmp_path):
    # the four v1.712 forms (review iter-575): a function returning the JSON, a name bound to it,
    # lines stored into a list and joined, a function returning such a list; and what is not found
    (tmp_path / "test_new.py").write_text(
        "import hashlib, json\n"
        "def text(values):\n"
        "    return json.dumps(values, separators=(',', ':'))\n"
        "def lines(values):\n"
        "    out = []\n"
        "    for value in values:\n"
        "        got = json.dumps(value, sort_keys=True)\n"
        "        out.append(got)\n"
        "    return out\n"
        "def test_pins(path, values):\n"
        "    assert hashlib.sha256(text(values).encode()).hexdigest() == 'a'\n"
        "    blob = json.dumps(values).encode()\n"
        "    assert hashlib.sha256(blob).hexdigest() == 'b'\n"
        "    parts = []\n"
        "    parts.append(json.dumps(values))\n"
        "    assert hashlib.sha256(''.join(parts).encode()).hexdigest() == 'c'\n"
        "    joined = lines(values)\n"
        "    assert hashlib.sha256('\\n'.join(joined).encode()).hexdigest() == 'd'\n"
        "    path.write_text(json.dumps(values))\n"
        "    assert hashlib.sha256(path.read_bytes()).hexdigest() == 'e'\n"
        "    assert hashlib.sha256(json.dumps(values).encode()).hexdigest() == 'f'\n"
        "    assert decision_sha256(json.loads(text(values))) == 'g'\n"
        "    assert hashlib.sha256(run(blob)).hexdigest() == 'h'\n", encoding="utf-8")
    found = two_step_hash_sites(tmp_path)
    assert [line[-3:] for _, line in found] == ["'a'", "'b'", "'c'", "'d'"]
    assert {name for name, _ in found} == {"test_new.py"}
    # the one-expression form is the other guard's, so each site is found once
    assert json_hash_sites(tmp_path) == [
        ("test_new.py", "assert hashlib.sha256(json.dumps(values).encode()).hexdigest() == 'f'")]


def test_names_and_functions_resolve_in_their_scope(tmp_path):
    # review iter-576 must-fix 1: a module name read inside a function, directly or through a helper;
    # should-fix 2: a nested helper of the same name in another test, or a local that shadows, is not JSON
    (tmp_path / "test_new.py").write_text(
        "import hashlib, json\n"
        "BLOB = json.dumps({'quality_lb': 0.5}).encode()\n"
        "def blob():\n"
        "    return BLOB\n"
        "def test_module_name():\n"
        "    assert hashlib.sha256(BLOB).hexdigest() == 'a'\n"
        "    assert hashlib.sha256(blob()).hexdigest() == 'b'\n"
        "def test_shadowed():\n"
        "    BLOB = b'fixed'\n"
        "    assert hashlib.sha256(BLOB).hexdigest() == 'x'\n"
        "def test_nested_json(values):\n"
        "    def text():\n"
        "        return json.dumps(values)\n"
        "    def inner():\n"
        "        return hashlib.sha256(text().encode()).hexdigest() == 'c'\n"
        "    assert inner()\n"
        "def test_nested_constant():\n"
        "    def text():\n"
        "        return 'fixed'\n"
        "    assert hashlib.sha256(text().encode()).hexdigest() == 'y'\n", encoding="utf-8")
    found = two_step_hash_sites(tmp_path)
    assert [line.rsplit(" == ", 1)[1] for _, line in found] == ["'a'", "'b'", "'c'"]


def test_a_new_pin_without_the_helper_is_found_even_over_two_lines(tmp_path):
    (tmp_path / "test_new.py").write_text(
        "import hashlib, json\n"
        "def sha(value):\n"
        "    return hashlib.sha256(\n"
        "        json.dumps(value, sort_keys=True).encode()).hexdigest()\n"
        "def ok(value):\n"
        "    return decision_sha256(value)\n", encoding="utf-8")
    (tmp_path / "decision_hash.py").write_text(
        "hashlib.sha256(json.dumps(neutral(value)).encode())\n", encoding="utf-8")
    assert json_hash_sites(tmp_path) == [("test_new.py", "return hashlib.sha256(")]


def test_neutral_rounds_promote_s_and_drift_s_bounds_from_v1_715():
    """DESIGN 4.3 v1.715 (row CI36): a paired limit may be negative, and a value that is no float stays."""
    x = -0.12345678901234567
    value = {"lower_bound": x, "p_value": 0.123456789012345, "rows": [{"all_time_lb": -x, "window_lb": None}]}
    assert neutral(value) == {"lower_bound": -0.123456789012, "p_value": 0.123456789012345,
                              "rows": [{"all_time_lb": 0.123456789012, "window_lb": None}]}


def test_neutral_rounds_each_bound_key_at_any_depth_and_nothing_else():
    x = 0.12345678901234567
    value = {"routing_cost": x, "parent_quality_lb": x, "delegate_quality_lb": None,
             "expected_cost_per_success_usd": x, "trials": 3,
             "candidates": ({"quality_lb": x, "list_cost": x}, [{"quality_lb": 0.0}])}
    assert BOUND_DIGITS == 12 and BOUND_KEYS == {
        "quality_lb", "parent_quality_lb", "delegate_quality_lb", "expected_cost_per_success_usd",
        "lower_bound", "all_time_lb", "window_lb"}  # the last three from v1.715 (row CI36)
    assert neutral(value) == {
        "routing_cost": x, "parent_quality_lb": 0.123456789012, "delegate_quality_lb": None,
        "expected_cost_per_success_usd": 0.123456789012, "trials": 3,
        "candidates": [{"quality_lb": 0.123456789012, "list_cost": x}, [{"quality_lb": 0.0}]]}
    assert value["candidates"][0]["quality_lb"] == x  # the value itself is not changed


@pytest.mark.parametrize("sort_keys", [True, False])
def test_a_value_without_a_bound_hashes_as_its_plain_json(sort_keys):
    value = {"b": [1, 2.5, None, "x"], "a": {"cost_usd": 0.12345678901234567, "rate": 1 / 3}}
    plain = hashlib.sha256(json.dumps(value, sort_keys=sort_keys).encode()).hexdigest()
    assert decision_sha256(value, sort_keys=sort_keys) == plain


def test_a_bound_one_bit_apart_under_the_two_values_of_z_hashes_the_same(monkeypatch):
    bounds = []
    for z in PLATFORM_Z:
        monkeypatch.setattr(stats_module, "NormalDist", FixedZ(z))
        bounds.append(wilson_lower_bound(37, 40))
    assert bounds[0] != bounds[1]
    assert len({decision_sha256({"quality_lb": b}) for b in bounds}) == 1


def test_design_and_the_changelog_state_the_version():
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    four = design[design.index("### 4.3 "):design.index("### 4.4 ")]
    assert four.count("  - v1.593 (row CI32): every test that hashes a decision or an "
                      "evaluation's result hashes it through one helper, tests/decision_hash.py,") == 1
    # the Status line is tests/test_design_status.py's: it holds one clause for each of the five
    # highest changelog versions, so no pin here names its head (review iter-442 should-fix 4)
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").splitlines()
    mine = [line for line in changelog if line.startswith("- v1.593 (")]
    assert len(mine) == 1 and "(4.3, row CI32)" in mine[0]


def test_design_and_the_changelog_state_v1_713():
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    four = design[design.index("### 4.3 "):design.index("### 4.4 ")]
    assert four.count("\n  - v1.713 (row CI34): the guard finds the two-step form too: a `sha256(` call whose "
                      "argument carries JSON text ") == 1
    assert "recomputed through `decision_sha256` at its stated version (2caa7ee, 8235c66, 9c392d2 and 0c8233a)" in four
    assert sum(count for count, _ in TWO_STEP_NO_BOUND.values()) == 7  # the bullet's "six", "seven" from v1.845
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert changelog.count("\n- v1.713 (2026-11-28): spec and tests (4.3, row CI34).") == 1


def test_design_and_the_changelog_state_v1_714():
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    four = design[design.index("### 4.3 "):design.index("### 4.4 ")]
    assert four.count("\n  - v1.714 (row CI35): a pin of a command's printed output needs the helper as much "
                      "when that output prints a bound with every digit. ") == 1
    assert "each is recomputed at its stated version (e799012 and a5ec3c4), the same there and at v1.714 " in four
    # the bullet's two pins hash through the helper, and neither file hashes exact bytes any more
    for name in ("test_session_cli.py", "test_select_pair_cli.py"):
        text = (ROOT / "tests" / name).read_text(encoding="utf-8")
        assert "decision_sha256(" in text and "hashlib.sha256(" not in text, name
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert changelog.count("\n- v1.714 (2026-11-28): spec and tests (4.3, row CI35).") == 1
