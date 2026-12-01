"""`model-routing promote --workflow` names the rules' first reason for a refused current (DESIGN 10 v1.760, row CHAIN9).

From v1.749 the command checks its challenger against the workflow's `checks`, and from v1.755 against `--policy` and
`--exclude`, but its current combination is the caller's running one and was never checked, so on the demo's files it
promoted the pick over `demo/atlas-mid` at both steps, which `select-workflow` refuses as `generator`, and said nothing
of it. From v1.760 the same screen and rule run on the current after the pairing and, when one refuses it, the text
form prints `current_refused: REASON` right after the `current` line and `--json` a `current_refused` key right after
`current`; the decision, every other key and every exit keep their values. README's v1.758 transcript gains the line
and its sentence is restated in the section's same bytes (5.2 v1.760). Committed ahead of the code (v1.760 red commit).
"""

import hashlib
import json
import shlex
from pathlib import Path

import pytest

from test_readme_production import paragraphs
from test_readme_trim import (CURRENT_REFUSED_LINE_V1_760, DEMO_PROMOTE_CLAUSE_V1_758, DEMO_PROMOTE_CLAUSE_V1_760,
                              DEMO_PROMOTE_COMMAND_V1_758, DEMO_PROMOTE_LEAD_V1_758, GROWN_V1_760, README_SHA256_V1_759,
                              WORKFLOWS, WORKFLOWS_CAP, size, without_v1_760)

from model_routing import load_records, run_demo
from model_routing.cli import main

ROOT = Path(__file__).resolve().parents[1]
MID, NANO, MAX = "demo/atlas-mid", "demo/birch-nano", "demo/atlas-max"
BOTH_MID = f"demo_extract={MID},demo_verify={MID}"
NANO_MID = f"demo_extract={NANO},demo_verify={MID}"
BOTH_NANO = f"demo_extract={NANO},demo_verify={NANO}"
MAX_MID = f"demo_extract={MAX},demo_verify={MID}"  # one family, atlas; run lines added for it below
POLICIES = {"atlas-out": {"allowed_families": ["birch"]}, "birch-out": {"allowed_families": ["atlas"]},
            "no-max": {"allowed_routes": [NANO, MID]}}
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
    workflow without `checks`, and one policy file per POLICIES key."""
    folder = tmp_path_factory.mktemp("demo")
    run_demo(folder)
    rows = load_records(folder / "workflow-runs.jsonl")
    assert len(rows) == 180
    copies = [dict(row, routes=[{"step": "demo_extract", "route": MAX}, row["routes"][1]]) for row in rows[120:]]
    assert all([r["route"] for r in row["routes"]] == [MID, MID] for row in rows[120:])
    (folder / "runs-plus.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows + copies), encoding="utf-8")
    assert main(["calibrate", "--results", str(folder / "workflow-runs.jsonl"), "--stats", str(folder / "ws.json"),
                 "--workflows", str(folder / "workflows.json")]) == 0
    flows = json.loads((folder / "workflows.json").read_text(encoding="utf-8"))
    assert flows["workflows"][0].pop("checks") == {"demo_verify": "demo_extract"}
    (folder / "plain.json").write_text(json.dumps(flows), encoding="utf-8")
    for name, policy in POLICIES.items():
        (folder / f"policy-{name}.json").write_text(json.dumps(policy), encoding="utf-8")
    return folder


def base(folder, current=BOTH_MID, challenger=NANO_MID, workflows="workflows.json"):
    return ["promote", "--workflow", "demo_review", "--workflows", str(folder / workflows),
            "--results", str(folder / "runs-plus.jsonl"), "--tasks", str(folder / "workflow-tasks.json"),
            "--stats", str(folder / "ws.json"), "--registry", str(folder / "models.json"),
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
    assert size(text, WORKFLOWS) == 8_518 and WORKFLOWS_CAP - size(text, WORKFLOWS) == 482
    assert SENTENCE.isascii() and "v1." not in SENTENCE and "DESIGN.md" not in SENTENCE


def test_the_readme_less_the_two_changes_has_v1_759_s_bytes():
    text = read("README.md")
    old = without_v1_760(text)
    assert len(old.encode("utf-8")) == len(text.encode("utf-8"))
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

def test_the_spec_changelog_and_status_state_v1_760():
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
    assert status.startswith("Status: v1.760, 2026-12-01 (v1.760, spec, code, docs and tests: `promote --workflow` "
                             "prints one `current_refused` line")
    assert status.count("(row CHAIN9); v1.759, spec, code, docs and tests: ") == 1
    assert status.endswith("(row GATE2); earlier versions are in CHANGELOG.md)") and "(row CHAIN7)" not in status
    changelog = read("CHANGELOG.md").rstrip("\n").splitlines()
    assert changelog[-1].startswith("- v1.760 (2026-12-01): spec, code, docs and tests (10, 5.2, row CHAIN9). ")
    assert len(changelog[-1].encode("utf-8")) <= 600
    for text in (body, readme, status, changelog[-1]):
        assert text.isascii() and "\u2014" not in text and "\u2013" not in text
