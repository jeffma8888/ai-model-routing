"""`model-routing promote --workflow` names the rules' first reason for a refused current (DESIGN 10 v1.760, row CHAIN9).

From v1.749 the command checks its challenger against the workflow's `checks`, and from v1.755 against `--policy` and
`--exclude`, but its current combination is the caller's running one and was never checked, so on the demo's files it
promoted the pick over `demo/atlas-mid` at both steps, which `select-workflow` refuses as `generator`, and said nothing
of it. From v1.760 the same screen and rule run on the current after the pairing and, when one refuses it, the text
form prints `current_refused: REASON` right after the `current` line and `--json` a `current_refused` key right after
`current`; the decision, every other key and every exit keep their values. README's v1.758 transcript gains the line
and its sentence is restated in the section's same bytes (5.2 v1.760). Committed ahead of the code (v1.760 red commit).
From v1.761 (row T64, review iter-632 should-fix 1) the module also checks every other reason 10 v1.760 names, the
screen's `region_unavailable` and `zdr_required` and the rule's `generator_unknown`, and both cases it states print
no line and no key: a `below_bar` current and one the workflow's checks pass. No code changes at v1.761.
"""

import hashlib
import json
import re
import shlex
from pathlib import Path

import pytest

from test_readme_production import paragraphs
from test_readme_trim import GROWN_V1_898, GROWN_V1_902, GROWN_V1_907, GROWN_V1_909, GROWN_V1_927, GROWN_V1_928, GROWN_V1_953, GROWN_V1_956, GROWN_V1_1010, GROWN_V1_1023, GROWN_V1_1032, GROWN_V1_1035, ADDED_V1_980, ADDED_V1_919, GROWN_V1_922  # v1.898 (row DOC82)
from test_readme_trim import GROWN_V1_820  # v1.820 (row DOC67)
from test_readme_trim import ADDED_V1_824  # v1.824 (row E28b)
from test_readme_trim import GROWN_V1_832  # v1.832 (row E28d)
from test_readme_trim import (ADDED_V1_762, ADDED_V1_771, CUT_V1_773, ADDED_V1_774, ADDED_V1_776, ADDED_V1_781, ADDED_V1_782, ADDED_V1_783, ADDED_V1_804, ADDED_V1_807, CURRENT_REFUSED_LINE_V1_760, DEMO_PROMOTE_CLAUSE_V1_758, DEMO_PROMOTE_CLAUSE_V1_760,
                              DEMO_PROMOTE_COMMAND_V1_758, DEMO_PROMOTE_LEAD_V1_758, GROWN_V1_760, README_SHA256_V1_759,
                              WORKFLOWS, WORKFLOWS_CAP, size, without_v1_760)

from model_routing import load_records, run_demo
from model_routing.cli import main
from test_readme_trim import ADDED_V1_850  # v1.850 (row DOC70)
from test_readme_trim import GROWN_V1_851  # v1.851 (row T115)
from test_readme_trim import GROWN_V1_852  # v1.852 (row T116)
from test_readme_trim import GROWN_V1_869  # v1.869 (row DOC72)
from test_readme_trim import ADDED_V1_870  # v1.870 (row DOC73)
from test_readme_trim import ADDED_V1_872  # v1.872 (row DOC76)
from test_readme_trim import GROWN_V1_875  # v1.875 (row BUDGET7b)
from test_readme_trim import ADDED_V1_885  # v1.885 (row DOC77)
from test_readme_trim import GROWN_V1_886  # v1.886 (row DOC78)
from test_readme_trim import GROWN_V1_887  # v1.887 (row T130)
from test_readme_trim import GROWN_V1_888  # v1.888 (row T131)
from test_readme_trim import ADDED_V1_889  # v1.889 (row DOC79)
from test_readme_trim import ADDED_V1_897  # v1.897 (row DOC81)
from test_readme_trim import ADDED_V1_1077  # v1.1077 (row TAG2): the tag:delegated sentence

ROOT = Path(__file__).resolve().parents[1]
MID, NANO, MAX = "demo/atlas-mid", "demo/birch-nano", "demo/atlas-max"
BOTH_MID = f"demo_extract={MID},demo_verify={MID}"
NANO_MID = f"demo_extract={NANO},demo_verify={MID}"
BOTH_NANO = f"demo_extract={NANO},demo_verify={NANO}"
MAX_MID = f"demo_extract={MAX},demo_verify={MID}"  # one family, atlas; run lines added for it below
MID_NANO = f"demo_extract={MID},demo_verify={NANO}"  # two families, so the check passes; run lines added for it below
NANO_MAX = f"demo_extract={NANO},demo_verify={MAX}"  # atlas-max at the second step; run lines added for it below
POLICIES = {"atlas-out": {"allowed_families": ["birch"]}, "birch-out": {"allowed_families": ["atlas"]},
            "no-max": {"allowed_routes": [NANO, MID]}, "us": {"region": "us"}, "zdr": {"require_zdr": True}}
SENTENCE = ("The demo's run lines carry an `item`, run i of each combination answering the same input, so "
            "`promote --workflow` can set the pick against `demo/atlas-mid` at both steps on all 60 items, as "
            "if that combination ran today; `current_refused` names why `select-workflow` refuses it. With a "
            "margin of 0.05 it prints `hold`; with 0.1 it promotes the pick as `non_inferior`, since the paired "
            "lower bound, -0.094971, is over -0.1:")
KEYS_V1_745 = ["workflow", "current", "challenger", "current_mean_cost", "challenger_mean_cost", "decision", "basis",
               "pairs", "unpaired", "current_only", "challenger_only", "current_rate", "challenger_rate", "difference",
               "p_value", "lower_bound", "margin", "cheaper", "alpha", "min_pairs"]


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    """The demo's folder: its run lines with `demo/atlas-max` then `demo/atlas-mid` added as a copy of
    `demo/atlas-mid` at both steps, the stats file of the demo's own lines, its workflows file (checks), the same
    workflow without `checks`, and one policy file per POLICIES key. From v1.761 (row T64) also: those run lines
    with `demo/atlas-mid` then `demo/birch-nano` added as a copy of `demo/atlas-mid` at both steps and
    `demo/birch-nano` then `demo/atlas-max` as a copy of `demo/birch-nano` then `demo/atlas-mid`, the stats file
    of all of them, the demo's registry with every model served in `us` with no retention but `demo/atlas-max`,
    served in `eu` alone and keeping prompts (the demo's states neither), and the demo's registry less
    `demo/atlas-max`."""
    folder = tmp_path_factory.mktemp("demo")
    run_demo(folder)
    rows = load_records(folder / "workflow-runs.jsonl")
    assert len(rows) == 180
    copies = [dict(row, routes=[{"step": "demo_extract", "route": MAX}, row["routes"][1]]) for row in rows[120:]]
    assert all([r["route"] for r in row["routes"]] == [MID, MID] for row in rows[120:])
    (folder / "runs-plus.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows + copies), encoding="utf-8")
    more = [dict(row, routes=[row["routes"][0], {"step": "demo_verify", "route": NANO}]) for row in rows[120:]]
    assert all([r["route"] for r in row["routes"]] == [NANO, MID] for row in rows[60:120])
    more += [dict(row, routes=[row["routes"][0], {"step": "demo_verify", "route": MAX}]) for row in rows[60:120]]
    (folder / "runs-more.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows + copies + more),
                                            encoding="utf-8")
    assert main(["calibrate", "--results", str(folder / "runs-more.jsonl"), "--stats", str(folder / "ws-more.json"),
                 "--workflows", str(folder / "workflows.json")]) == 0
    registry = json.loads((folder / "models.json").read_text(encoding="utf-8"))
    assert MAX in [m["id"] for m in registry["models"]]
    assert not any("regions" in m or "zero_data_retention" in m for m in registry["models"])
    stated = [dict(m, regions=["eu"] if m["id"] == MAX else ["us"], zero_data_retention=m["id"] != MAX)
              for m in registry["models"]]
    (folder / "models-stated.json").write_text(json.dumps(dict(registry, models=stated)), encoding="utf-8")
    (folder / "models-no-max.json").write_text(
        json.dumps(dict(registry, models=[m for m in registry["models"] if m["id"] != MAX])), encoding="utf-8")
    assert main(["calibrate", "--results", str(folder / "workflow-runs.jsonl"), "--stats", str(folder / "ws.json"),
                 "--workflows", str(folder / "workflows.json")]) == 0
    flows = json.loads((folder / "workflows.json").read_text(encoding="utf-8"))
    assert flows["workflows"][0].pop("checks") == {"demo_verify": "demo_extract"}
    (folder / "plain.json").write_text(json.dumps(flows), encoding="utf-8")
    for name, policy in POLICIES.items():
        (folder / f"policy-{name}.json").write_text(json.dumps(policy), encoding="utf-8")
    return folder


def base(folder, current=BOTH_MID, challenger=NANO_MID, workflows="workflows.json", registry="models.json",
         results="runs-plus.jsonl", stats="ws.json"):
    return ["promote", "--workflow", "demo_review", "--workflows", str(folder / workflows),
            "--results", str(folder / results), "--tasks", str(folder / "workflow-tasks.json"),
            "--stats", str(folder / stats), "--registry", str(folder / registry),
            "--current", current, "--challenger", challenger, "--margin", "0.10"]


def policy(folder, name):
    return ["--policy", str(folder / f"policy-{name}.json")]


def run(capsys, argv):
    capsys.readouterr()
    code = main(argv)
    out, err = capsys.readouterr()
    return code, out, err


def with_line(out, reason):
    """`out`, the text form with no line, with `current_refused: REASON` right after its `current` line."""
    lines = out.splitlines(keepends=True)
    assert lines[1].startswith("current:              ")
    return "".join(lines[:2] + [f"{'current_refused:':<22}{reason}\n"] + lines[2:])


def files(folder):
    return sorted((p.name, p.stat().st_size, p.stat().st_mtime_ns) for p in folder.iterdir())


# ---- the done-criteria: a refused current -------------------------------------------------------------------------

def test_the_demo_s_current_is_refused_as_generator_with_the_plain_run_s_decision(demo, capsys):
    before = files(demo)
    code, plain, err = run(capsys, base(demo, workflows="plain.json"))
    assert (code, err) == (0, "") and "current_refused" not in plain
    assert run(capsys, base(demo)) == (0, with_line(plain, "generator"), "")
    assert "current_refused:      generator\ncurrent_mean_cost" not in with_line(plain, "generator")
    assert "\ndecision:             promote\n" in plain and "\npairs:                60\n" in plain
    assert files(demo) == before


def test_json_gains_one_key_right_after_current_and_keeps_every_other_value(demo, capsys):
    code, plain, err = run(capsys, base(demo, workflows="plain.json") + ["--json"])
    assert (code, err) == (0, "") and list(json.loads(plain)) == KEYS_V1_745
    code, out, err = run(capsys, base(demo) + ["--json"])
    shown = json.loads(out)
    assert (code, err) == (0, "") and shown["current_refused"] == "generator"
    assert list(shown) == KEYS_V1_745[:2] + ["current_refused"] + KEYS_V1_745[2:]
    assert {k: v for k, v in shown.items() if k != "current_refused"} == json.loads(plain)
    assert out == json.dumps(shown, indent=2) + "\n"


def test_one_family_at_both_steps_is_refused_as_generator_family(demo, capsys):
    code, out, err = run(capsys, base(demo, current=MAX_MID, workflows="plain.json"))
    assert (code, err) == (0, "") and "current_refused" not in out
    assert run(capsys, base(demo, current=MAX_MID)) == (0, with_line(out, "generator_family"), "")
    assert "current:              demo_extract=demo/atlas-max, demo_verify=demo/atlas-mid\n" in out


@pytest.mark.parametrize("rules, reason", [(["--exclude", MAX], "excluded_model"),
                                           (["--exclude", "demo/cedar-writer", "--exclude", MAX], "excluded_model"),
                                           ("no-max", "policy_excluded")])
def test_the_screen_s_reason_comes_before_the_rule_s(demo, capsys, rules, reason):
    """atlas-max then atlas-mid: the rule gives generator_family, but the screen runs first (4.8 v1.739 and v1.747),
    and the challenger, birch-nano then atlas-mid, is barred by neither."""
    shown = policy(demo, rules) if isinstance(rules, str) else rules
    code, out, err = run(capsys, base(demo, current=MAX_MID, workflows="plain.json"))
    assert run(capsys, base(demo, current=MAX_MID) + shown) == (0, with_line(out, reason), "")
    assert run(capsys, base(demo, current=MAX_MID, workflows="plain.json") + shown) == (0, with_line(out, reason), "")


@pytest.mark.parametrize("rules, reason", [(["--exclude", NANO], "excluded_model"), ("birch-out", "policy_excluded")])
def test_on_the_workflow_without_checks_the_screen_alone_refuses_the_current(demo, capsys, rules, reason):
    """birch-nano then atlas-mid as the current against atlas-mid at both steps, admitted without the checks."""
    shown = policy(demo, rules) if isinstance(rules, str) else rules
    argv = base(demo, current=NANO_MID, challenger=BOTH_MID, workflows="plain.json")
    code, out, err = run(capsys, argv)
    assert (code, err) == (0, "") and "current_refused" not in out
    assert run(capsys, argv + shown) == (0, with_line(out, reason), "")
    code, plain, _ = run(capsys, argv + ["--json"])
    code, refused, _ = run(capsys, argv + shown + ["--json"])
    assert code == 0 and json.loads(refused).pop("current_refused") == reason
    assert {k: v for k, v in json.loads(refused).items() if k != "current_refused"} == json.loads(plain)


# ---- what keeps its bytes -----------------------------------------------------------------------------------------

@pytest.mark.parametrize("extra", [[], ["--json"]])
def test_an_admitted_current_prints_no_line_and_no_key(demo, capsys, extra):
    argv = base(demo, current=NANO_MID, challenger=BOTH_MID, workflows="plain.json") + extra
    code, out, err = run(capsys, argv)
    assert (code, err) == (0, "") and "current_refused" not in out
    if extra:
        assert list(json.loads(out)) == KEYS_V1_745
    # a policy that bars no route of the current runs the screen and finds nothing
    assert run(capsys, argv + policy(demo, "birch-out")[:1] + [str(demo / "policy-no-max.json")]) == (0, out, "")


def test_a_refused_challenger_still_exits_3_with_nothing_on_stdout(demo, capsys):
    shown = BOTH_NANO.replace(",", ", ")
    assert run(capsys, base(demo, challenger=BOTH_NANO)) == (
        3, "", f"error: challenger {shown} is not admitted on workflow demo_review: generator\n")
    assert run(capsys, base(demo) + policy(demo, "atlas-out")) == (
        3, "", f"error: challenger {NANO_MID.replace(',', ', ')} is not admitted on workflow demo_review: "
               "policy_excluded\n")


# ---- every other reason, and the two silent cases (v1.761, row T64, review iter-632 should-fix 1) ----------------

def same_but_the_key(refused, plain, reason):
    """`refused`, a `--json` output, is `plain` with one `current_refused` key, `reason`, right after `current`."""
    shown, bare = json.loads(refused), json.loads(plain)
    assert list(shown) == list(bare)[:2] + ["current_refused"] + list(bare)[2:] and list(bare) == KEYS_V1_745
    assert shown.pop("current_refused") == reason and shown == bare


@pytest.mark.parametrize("name, reason", [("us", "region_unavailable"), ("zdr", "zdr_required")])
def test_a_region_or_retention_policy_refuses_the_current_before_the_rule(demo, capsys, name, reason):
    """atlas-max then atlas-mid against birch-nano then atlas-mid, on the registry where atlas-max alone is served
    outside `us` and keeps prompts: the policy's region or retention rule bars the current and passes the challenger,
    and with the checks the rule's generator_family gives way to it, the screen running first (4.8 v1.739)."""
    plain = base(demo, current=MAX_MID, workflows="plain.json", registry="models-stated.json")
    code, out, err = run(capsys, plain)
    assert (code, err) == (0, "") and "current_refused" not in out
    assert run(capsys, base(demo, current=MAX_MID, workflows="plain.json")) == (0, out, "")  # the regions alone: none
    assert run(capsys, plain + policy(demo, name)) == (0, with_line(out, reason), "")
    checked = base(demo, current=MAX_MID, registry="models-stated.json")
    assert run(capsys, checked) == (0, with_line(out, "generator_family"), "")
    assert run(capsys, checked + policy(demo, name)) == (0, with_line(out, reason), "")
    code, refused, err = run(capsys, plain + policy(demo, name) + ["--json"])
    assert (code, err) == (0, "")
    same_but_the_key(refused, run(capsys, plain + ["--json"])[1], reason)
    # the demo's own registry states no region or retention, so the same policy bars the challenger as well
    shown = NANO_MID.replace(",", ", ")
    assert run(capsys, base(demo, current=MAX_MID, workflows="plain.json") + policy(demo, name)) == (
        3, "", f"error: challenger {shown} is not admitted on workflow demo_review: {reason}\n")


@pytest.mark.parametrize("rules, registry, reason", [(["--exclude", MAX], "models.json", "excluded_model"),
                                                     ("us", "models-stated.json", "region_unavailable"),
                                                     ("zdr", "models-stated.json", "zdr_required")])
def test_the_screen_reads_the_current_s_second_step_too(demo, capsys, rules, registry, reason):
    """birch-nano then atlas-max, with run lines added for it, against birch-nano then atlas-mid: the barred route is
    the current's second, and with the checks the rule passes it (two families), so only the screen refuses it."""
    shown = policy(demo, rules) if isinstance(rules, str) else rules
    plain = base(demo, current=NANO_MAX, workflows="plain.json", registry=registry, results="runs-more.jsonl")
    code, out, err = run(capsys, plain)
    assert (code, err) == (0, "") and "current_refused" not in out
    assert f"\n{'current:':<22}{NANO_MAX.replace(',', ', ')}\n" in out
    assert run(capsys, plain + shown) == (0, with_line(out, reason), "")
    checked = base(demo, current=NANO_MAX, registry=registry, results="runs-more.jsonl")
    assert run(capsys, checked) == (0, out, "")
    assert run(capsys, checked + shown) == (0, with_line(out, reason), "")


def test_a_current_route_the_registry_lacks_is_refused_as_generator_unknown(demo, capsys):
    """On the demo's registry less atlas-max the rule cannot read the current's demo_extract route, while both of
    the challenger's routes are in it; the screen, given an exclusion and no policy, passes the unknown ID."""
    plain = base(demo, current=MAX_MID, workflows="plain.json", registry="models-no-max.json")
    code, out, err = run(capsys, plain)
    assert (code, err) == (0, "") and "current_refused" not in out
    assert run(capsys, base(demo, current=MAX_MID, workflows="plain.json")) == (0, out, "")
    checked = base(demo, current=MAX_MID, registry="models-no-max.json")
    assert run(capsys, checked) == (0, with_line(out, "generator_unknown"), "")
    assert run(capsys, checked + ["--exclude", "demo/cedar-writer"]) == (0, with_line(out, "generator_unknown"), "")
    code, refused, err = run(capsys, checked + ["--json"])
    assert (code, err) == (0, "")
    same_but_the_key(refused, run(capsys, plain + ["--json"])[1], "generator_unknown")


def test_a_current_under_its_bar_prints_no_line_and_no_key(demo, capsys):
    """birch-nano at both steps, `below_bar` on the workflow without checks, against birch-nano then atlas-mid: its
    admission stays unchecked (v1.745), so no line, whether the screen runs or not."""
    code, table, err = run(capsys, ["select-workflow", "demo_review", "--workflows", str(demo / "plain.json"),
                                    "--tasks", str(demo / "workflow-tasks.json"), "--stats", str(demo / "ws.json"),
                                    "--registry", str(demo / "models.json")])
    [row] = [r for r in table.splitlines() if r.startswith(BOTH_NANO.replace(",", ", ") + " ")]
    assert (code, err) == (0, "") and row.split()[-1] == "below_bar"
    argv = base(demo, current=BOTH_NANO, workflows="plain.json")
    code, out, err = run(capsys, argv)
    assert (code, err) == (0, "") and "current_refused" not in out
    assert out.splitlines()[1:3] == [f"{'current:':<22}{BOTH_NANO.replace(',', ', ')}",
                                     f"{'challenger:':<22}{NANO_MID.replace(',', ', ')}"]
    assert run(capsys, argv + policy(demo, "no-max")) == (0, out, "")  # the screen runs and bars neither
    code, shown, err = run(capsys, argv + policy(demo, "no-max") + ["--json"])
    assert (code, err) == (0, "") and list(json.loads(shown)) == KEYS_V1_745
    assert json.loads(shown) == json.loads(run(capsys, argv + ["--json"])[1])


@pytest.mark.parametrize("extra", [[], ["--json"]])
def test_an_admitted_current_the_enabled_checks_pass_prints_no_line_and_no_key(demo, capsys, extra):
    """atlas-mid then birch-nano, two families, with run lines added for it and admitted by the stats file of them
    (select-workflow's reason), against birch-nano then atlas-mid on the workflow whose demo_verify checks
    demo_extract: the rule runs on the current and passes it, so the output is the one on the workflow without
    checks, with the screen run or not."""
    code, table, err = run(capsys, ["select-workflow", "demo_review", "--workflows", str(demo / "workflows.json"),
                                    "--tasks", str(demo / "workflow-tasks.json"), "--stats", str(demo / "ws-more.json"),
                                    "--registry", str(demo / "models.json")])
    [row] = [r for r in table.splitlines() if r.startswith(MID_NANO.replace(",", ", ") + " ")]
    assert (code, err) == (0, "") and row.split()[-1] == "admitted"
    argv = base(demo, current=MID_NANO, results="runs-more.jsonl", stats="ws-more.json") + extra
    code, out, err = run(capsys, argv)
    assert (code, err) == (0, "") and "current_refused" not in out
    plain = base(demo, current=MID_NANO, workflows="plain.json", results="runs-more.jsonl", stats="ws-more.json")
    assert run(capsys, plain + extra) == (0, out, "")
    assert run(capsys, base(demo, current=MID_NANO, results="runs-more.jsonl") + extra) == (0, out, "")  # stats unread
    assert run(capsys, argv + policy(demo, "no-max")) == (0, out, "")
    if extra:
        assert list(json.loads(out)) == KEYS_V1_745 and json.loads(out)["pairs"] == 60
    else:
        assert f"\n{'current:':<22}{MID_NANO.replace(',', ', ')}\n{'challenger:':<22}" in out
        assert "\npairs:                60\n" in out
    # the further copy leaves the demo's own current as it was: refused as generator
    assert run(capsys, base(demo, results="runs-more.jsonl") + extra) == run(capsys, base(demo) + extra)


# ---- README: the restated sentence and transcript -----------------------------------------------------------------

def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


def block(text):
    start = text.index(SENTENCE + "\n\n") + len(SENTENCE) + 2
    return text[start:text.index("\n```\n", start) + len("\n```")]


def test_the_restated_sentence_and_transcript_keep_the_section_s_bytes():
    text = read("README.md")
    [mine] = [p for p in paragraphs(text, WORKFLOWS) if p.startswith(DEMO_PROMOTE_LEAD_V1_758)]
    assert mine == SENTENCE and text.count(SENTENCE) == 1 and SENTENCE.count(DEMO_PROMOTE_CLAUSE_V1_760) == 1
    assert len(SENTENCE.encode("utf-8")) == 422 and len(block(text).encode("utf-8")) == 1_095
    assert GROWN_V1_760 == 0 and len(DEMO_PROMOTE_CLAUSE_V1_758) - len(DEMO_PROMOTE_CLAUSE_V1_760) == 32
    lines = block(text).splitlines()
    assert lines[1] == DEMO_PROMOTE_COMMAND_V1_758 and lines[3].startswith("current:              ")
    assert lines[4] + "\n" == CURRENT_REFUSED_LINE_V1_760 and lines[5].startswith("challenger:           ")
    assert len(lines) == 1 + 1 + 21 + 1
    assert size(text, WORKFLOWS) - ADDED_V1_897 == 8_518 and WORKFLOWS_CAP - size(text, WORKFLOWS) + ADDED_V1_897 == 482
    assert SENTENCE.isascii() and "v1." not in SENTENCE and "DESIGN.md" not in SENTENCE


def test_the_readme_less_the_two_changes_has_v1_759_s_bytes():
    text = read("README.md")
    old = without_v1_760(text)
    # from v1.762 (row DEL3a) without_v1_760 takes out the paragraph on the depth cap too
    # v1.820 (row DOC67): GROWN_V1_820, its restated rate-limit paragraph (tests/test_rate_limit_readme_v1_820.py)
    # v1.824 (row E28b): ADDED_V1_824, its RouterBench sentence (tests/test_evidence_routerbench_rate_limits.py)
    # v1.832 (row E28d): GROWN_V1_832, its evidence sentence and RouterBench Regenerate line (tests/test_evidence_workflow.py)
    # v1.850 (row DOC70): ADDED_V1_850, its health-rule paragraph (tests/test_health_readme.py)
    # v1.851 (row T115): GROWN_V1_851, its two restated paragraphs (tests/test_health_readme_v1_851.py)
    # v1.852 (row T116): GROWN_V1_852, its two restated clauses (tests/test_health_readme_v1_852.py)
    # v1.869 (row DOC72): GROWN_V1_869, its five trimmed paragraphs (tests/test_readme_room_v1_869.py)
    # v1.870 (row DOC73): ADDED_V1_870, its sentence on the request-limit replays (tests/test_readme_rate_limit_replays_v1_870.py)
    # v1.872 (row DOC76): ADDED_V1_872, its words on a 503's close (tests/test_readme_503_close_v1_872.py)
    # v1.875 (row BUDGET7b): GROWN_V1_875, its words on a limiter of your own in the rate-limit paragraph and the Limitations line (tests/test_readme_limiter_v1_875.py)
    # v1.885 (row DOC77): ADDED_V1_885, its sentence on the outage replay (tests/test_readme_outage_replay_v1_885.py)
    # v1.886 (row DOC78): GROWN_V1_886, its sentence on the whole-call deadline and the reworded outage one (tests/test_readme_deadline_v1_886.py)
    # v1.887 (row T130): GROWN_V1_887, its deadline sentence's record a monitor's (tests/test_readme_deadline_record_v1_887.py)
    # v1.888 (row T131): GROWN_V1_888, its deadline sentence's started entries running on (tests/test_readme_deadline_runs_on_v1_888.py)
    # v1.898 (row DOC82): GROWN_V1_898, its deadline sentence naming `.call_delegated` and the two clauses it drops for room (tests/test_readme_delegated_deadline_v1_898.py)
    # v1.902 (row DOC83): GROWN_V1_902, its deadline sentence naming `.call_pair` and a pair harness's time left (tests/test_readme_pair_deadline_v1_902.py)
    # v1.907 (row DOC84): GROWN_V1_907, its deadline sentence naming the shed shadow and the strong leg and procedure call not made, and the two clauses it drops for room (tests/test_readme_later_calls_deadline_v1_907.py)
    # v1.909 (row DOC89): GROWN_V1_909, its deadline sentence naming a procedure's `fn` reading the time left, and the sliced-call clause it drops for room (tests/test_readme_procedure_time_left_v1_909.py)
    # v1.927 (row DEL1ic, part DEL1ic2): GROWN_V1_927, its pair-paragraph clause on `report --sides` and the two clauses it drops for room (tests/test_readme_report_sides_v1_927.py)
    # v1.928 (row DOC99): GROWN_V1_928, the `--sides` clause naming `--current-prices REGISTRY` (tests/test_readme_current_prices_v1_928.py)
    # v1.953 (row LOG3b): GROWN_V1_953, the write-errors sentence less the three clauses dropped for room (tests/test_readme_write_errors_v1_953.py)
    # v1.956 (row LOG2b): GROWN_V1_956, the keep_records sentence naming `load_logs([path])` (tests/test_readme_live_log_v1_956.py)
    # v1.1010 (row CAL7c): GROWN_V1_1010, step 9's lock sentence less the pin sentence and the promote lead-in dropped for room (tests/test_readme_stale_lock_v1_1010.py)
    # v1.1023 (row OUT4b): GROWN_V1_1023, the promote paragraph's rotated-FILE sentence less the cheaper-challenger clause dropped for room (tests/test_readme_promote_rotated_v1_1023.py)
    # v1.1032 (row DOC114): GROWN_V1_1032, step 9's lock sentence restated with the cost of a left lock, any host's lock by age and the margin's pointer (tests/test_readme_stale_lock_words_v1_1032.py)
    # v1.1035 (row DOC116): GROWN_V1_1035, the savings clause before build cost and the record-format clause 9 bytes shorter (tests/test_readme_savings_caveat_v1_1035.py)
    # v1.889 (row DOC79): ADDED_V1_889, its bullet on the adapter's redaction (tests/test_readme_redaction_v1_889.py)
    # v1.897 (row DOC81): ADDED_V1_897, its paragraph on the run's deadline (tests/test_readme_workflow_deadline_v1_897.py)
    # v1.919 (row DOC91): ADDED_V1_919, its `--panel-oracle-k` bullet in the evaluate subsection (tests/test_readme_panel_bound_v1_919.py)
    # v1.922 (row ENSEMBLE4c): GROWN_V1_922, the `--panel-oracle-k` bullet's LLMRouterBench words (tests/test_readme_panel_bound_v1_922.py)
    assert len(old.encode("utf-8")) == len(text.encode("utf-8")) - ADDED_V1_762 - ADDED_V1_771 + CUT_V1_773 - ADDED_V1_774 - ADDED_V1_776 - ADDED_V1_781 - ADDED_V1_782 - ADDED_V1_783 - ADDED_V1_804 - GROWN_V1_820 - ADDED_V1_850 - GROWN_V1_851 - GROWN_V1_852 - GROWN_V1_869 - ADDED_V1_870 - ADDED_V1_872 - GROWN_V1_875 - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 - ADDED_V1_1077 - ADDED_V1_980 - ADDED_V1_919 - GROWN_V1_922 - ADDED_V1_889 - ADDED_V1_897 - ADDED_V1_807 - ADDED_V1_824 - GROWN_V1_832  # from v1.773 (row P2c3) plus CUT_V1_773, the bytes it took out of the evidence summary
    assert hashlib.sha256(old.encode("utf-8")).hexdigest() == README_SHA256_V1_759


def test_the_transcript_matches_a_fresh_run_and_names_why_select_workflow_refuses_the_current(tmp_path, capsys,
                                                                                            monkeypatch):
    run_demo(tmp_path / "demo-run")
    monkeypatch.chdir(tmp_path)
    assert main(shlex.split("calibrate --results demo-run/workflow-runs.jsonl --stats demo-run/workflow-stats.json "
                            "--workflows demo-run/workflows.json")) == 0
    shown = block(read("README.md"))
    body = shown[len("```text\n" + DEMO_PROMOTE_COMMAND_V1_758 + "\n"):-len("```")]
    assert run(capsys, shlex.split(DEMO_PROMOTE_COMMAND_V1_758[len("$ model-routing "):])) == (0, body, "")
    code, out, err = run(capsys, shlex.split("select-workflow demo_review --workflows demo-run/workflows.json --tasks "
                                             "demo-run/workflow-tasks.json --stats demo-run/workflow-stats.json "
                                             "--registry demo-run/models.json"))
    [row] = [r for r in out.splitlines() if r.startswith("demo_extract=demo/atlas-mid, demo_verify=demo/atlas-mid ")]
    assert code == 0 and row.split()[-1] == "generator" == CURRENT_REFUSED_LINE_V1_760.split()[-1]


# ---- the spec, the changelog and the Status line ------------------------------------------------------------------

def test_the_spec_and_changelog_state_v1_760_and_its_clause_has_left_the_status_line():
    # named test_the_spec_changelog_and_status_state_v1_760 until row T131a (at v1.1134, review iter-1124 should-fix 2)
    design = read("DESIGN.md")
    ten = design.split("\n## 10. ", 1)[1].split("\n## 11. ", 1)[0]
    lines = ten.splitlines()
    [mine] = [line for line in lines if line.startswith("- v1.760 `promote --workflow`'s `current_refused` line (row CHAIN9")]
    at = lines.index(mine)
    assert lines[at - 1].startswith("  - Not in this version: README naming the options (row DOC62")
    body = "\n".join(lines[at:at + 7])
    for words in ("the line advises and refuses nothing",
                  "v1.755's screen, run only given `--policy` or an `--exclude` ID, then v1.749's rule on W's `checks`",
                  "Its admission stays unchecked (v1.745)",
                  "one line `current_refused: REASON`, the key and its colon padded to 22 characters",
                  "with `--json` one key `current_refused`, its value the reason, right after `current`",
                  "When neither rule refuses the current there is no line and no key",
                  "The line is worked out after the pairing",
                  "Why `promote --task` needs no such line",
                  "Tests (tests/test_promote_current_refused.py)"):
        assert body.count(words) == 1, words
    assert [line[:4] for line in lines[at + 1:at + 7]] == ["  - "] * 6 and not lines[at + 7].startswith("  - ")
    assert ten.count("From v1.760 the command names the rule's reason for it in a `current_refused` line") == 1
    assert ten.count("the current combination is not screened, though from v1.760 the screen's reason for it is "
                     "printed as `current_refused` (v1.760).") == 1
    [readme] = [line for line in design.splitlines() if line.startswith("- v1.760 README current refusal (row CHAIN9")]
    assert design.index("### 5.2 ") < design.index(readme) < design.index("## 6. ")
    assert design.splitlines()[design.splitlines().index(readme) - 1].startswith("- v1.759 README refusal line")
    for words in ("the sentence is 422 bytes, the block 1,095", "the section keeps its 8,518 bytes of its 9,000",
                  "The README less those two changes has v1.759's bytes", "`without_v1_760`"):
        assert readme.count(words) == 1, words
    status = design.splitlines()[2]
    # from v1.761 (row T64) its clause came second, right after v1.761's, and from v1.764 (row T65) it ended the
    # line, v1.759's having left it; from v1.765 (row BATCH1a) it is in CHANGELOG.md alone
    assert "; v1.760, " not in status and "; v1.759, " not in status and "(row CHAIN9)" not in status
    assert status.endswith("(row PROMCOMB1); earlier versions are in CHANGELOG.md)") and "(row CHAIN7)" not in status
    changelog = read("CHANGELOG.md").rstrip("\n").splitlines()
    # from v1.761 (row T64) each changelog line below is one further from the end
    # from v1.762 (row DEL3a) each changelog line below is one further from the end
    # from v1.763 (row DEL4) each changelog line below is one further from the end
    # from v1.764 (row T65) each changelog line below is one further from the end
    # from v1.765 (row BATCH1a) each changelog line below is one further from the end
    # from v1.766 (row DOC63) each changelog line below is one further from the end
    # from v1.767 (row BATCH1b) each changelog line below is one further from the end
    # from v1.768 (row BATCH1d) each changelog line below is one further from the end
    # from v1.769 (row BATCH1e) each changelog line below is one further from the end
    # from v1.770 (row BATCH1c) each changelog line below is one further from the end
    # from v1.771 (row BATCH1g) each changelog line below is one further from the end
    assert changelog[-443].startswith("- v1.760 (2026-12-01): spec, code, docs and tests (10, 5.2, row CHAIN9). ")
    assert len(changelog[-443].encode("utf-8")) <= 600
    for text in (body, readme, status, changelog[-443]):
        assert text.isascii() and "\u2014" not in text and "\u2013" not in text


def test_the_spec_and_changelog_state_v1_761_and_its_clause_has_left_the_status_line():
    """Row T64: 10 v1.760's Tests sub-bullet names the five cases the module gained, and no code changes."""
    # named test_the_spec_changelog_and_status_state_v1_761 until row T131a (at v1.1134, review iter-1124 should-fix 2)
    design = read("DESIGN.md")
    ten = design.split("\n## 10. ", 1)[1].split("\n## 11. ", 1)[0]
    opening = "  - Tests (tests/test_promote_current_refused.py): "
    [tests] = [line for line in ten.splitlines() if line.startswith(opening)]
    head, added = tests.split(" From v1.761 (row T64) also: ")
    assert head.endswith("the challenger's exit-3 line unchanged, with nothing on stdout; and no file written.")
    for words in ("`demo/atlas-max` alone is served outside `us` and keeps prompts",
                  "refused as `region_unavailable` and `zdr_required` by a policy naming `us` or requiring no "
                  "retention, with the checks too, the screen's reason before the rule's `generator_family`",
                  "the demo's own registry, which states neither, barring the challenger as well",
                  "the same current refused as `generator_unknown`, with an `--exclude` ID too",
                  "on the workflow without checks or with them `demo/birch-nano` then `demo/atlas-max`, with run "
                  "lines added for it, refused at its second step as `excluded_model`, `region_unavailable` and "
                  "`zdr_required`",
                  "on the workflow without checks `demo/birch-nano` at both steps, `below_bar`, with no line and no "
                  "key, the screen run or not",
                  "`demo/atlas-mid` then `demo/birch-nano`, with run lines added for it and admitted by the stats file "
                  "of them, passing the checks with no line and no key, its output the one on the workflow without "
                  "checks."):
        assert added.count(words) == 1, words
    assert added.endswith("on the workflow without checks.") and tests.count("v1.761") == 1
    status = design.splitlines()[2]
    # from v1.762 (row DEL3a) its clause was second, right after v1.762's, and from v1.765 (row BATCH1a) it ended
    # the line, v1.760's having left it; from v1.766 (row DOC63) it is in CHANGELOG.md alone
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")
    assert "; v1.761, " not in status and "(row T64)" not in status
    assert re.findall(r"(?:\(|; )(v1\.\d+), ", status) == ["v1.1202", "v1.1201", "v1.1200", "v1.1199", "v1.1198"]
    assert status.endswith("(row PROMCOMB1); earlier versions are in CHANGELOG.md)") and "(row GATE2)" not in status
    assert len(status.encode("utf-8")) <= 6_000
    changelog = read("CHANGELOG.md").rstrip("\n").splitlines()
    assert changelog[-442].startswith("- v1.761 (2026-12-01): spec and tests (10, row T64). ")
    assert changelog[-442].endswith("Every package module, README byte and evidence file keeps its bytes.")
    assert len(changelog[-442].encode("utf-8")) <= 600
    for text in (added, status, changelog[-442]):
        assert text.isascii() and "\u2014" not in text and "\u2013" not in text
