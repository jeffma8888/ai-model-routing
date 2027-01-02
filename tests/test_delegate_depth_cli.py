"""DESIGN 13.7, 13.5 and 5.2 v1.762 (row DEL3a): `model-routing delegate --depth N` and README's paragraph on the cap.

`--depth N`, an integer of at least 0 checked as the arguments are parsed, so before any file is read, passes `depth=N`
to `decide_delegation` (13.1 v1.691); the eight text lines gain a ninth, `depth`, after `delegate_quality_lb`, and
`--json` holds the `depth` key, as `DelegationDecision.to_dict()` does for a stated depth (13.6 v1.691); without it every
output keeps its v1.761 bytes. At or past the task's `max_delegation_depth` the reason is `depth_cap` when the parent may
work inline at the bar, else the command exits 3 (13.5 v1.691).

The fixture is tests/test_output_reread_share_cli.py's, with the task's cap rewritten: cheap 1/2, mid 3/6 and best 10/20
USD per 1M tokens, best (99 of 100) and mid (95 of 100) clearing the 0.8 bar at `min_samples` 30 and cheap (70 of 100)
under it, C = 20,000, B = 300 and R = 200. Uncapped, the parent best hands the work to mid, `delegate_cheaper` at 0.020900
against 0.255000 inline (tests/test_brief_output_tokens_cli.py works both by hand), and the parent cheap hands it to mid,
`parent_below_bar`.
"""

import dataclasses
import hashlib
import json
from pathlib import Path

import pytest

from model_routing import NoModelClearsBar, Router, main
from model_routing.cli import _candidate_table
from test_output_reread_share import TASK, decide, plain_router
from test_output_reread_share_cli import TEXT_KEYS, delegate_args, delegate_files  # noqa: F401  (a fixture)
from test_readme_production import PRODUCTION, PRODUCTION_CAP, PRODUCTION_CAP_V1_629, cap_problems, paragraphs, size
from test_readme_trim import GROWN_V1_898, GROWN_V1_902, GROWN_V1_907, GROWN_V1_909, GROWN_V1_927, GROWN_V1_928, GROWN_V1_953, GROWN_V1_956, GROWN_V1_1010, GROWN_V1_1023, GROWN_V1_1032, GROWN_V1_1035  # v1.898 (row DOC82)
from test_readme_trim import GROWN_V1_820  # v1.820 (row DOC67)
from test_readme_trim import (ADDED_V1_762, ADDED_V1_771, ADDED_V1_804, BATCH_LEAD, DEPTH_LEAD, FOLLOW_LEAD, LATER, PAIR_LEAD, README_SHA256_V1_761,
                              without_later, without_v1_762, without_v1_765)
from test_readme_trim import ADDED_V1_850  # v1.850 (row DOC70)
from test_readme_trim import GROWN_V1_851  # v1.851 (row T115)
from test_readme_trim import GROWN_V1_852  # v1.852 (row T116)
from test_readme_trim import GROWN_V1_869  # v1.869 (row DOC72)
from test_readme_trim import ADDED_V1_870  # v1.870 (row DOC73)
from test_readme_trim import ADDED_V1_872  # v1.872 (row DOC76)
from test_readme_trim import ADDED_V1_875  # v1.875 (row BUDGET7b)
from test_readme_trim import ADDED_V1_885  # v1.885 (row DOC77)
from test_readme_trim import GROWN_V1_886  # v1.886 (row DOC78)
from test_readme_trim import GROWN_V1_887  # v1.887 (row T130)
from test_readme_trim import GROWN_V1_888  # v1.888 (row T131)

ROOT = Path(__file__).resolve().parents[1]
SENTENCE = ("A task's `\"max_delegation_depth\"` caps how deep hand-offs go: at `depth=N` (`delegate --depth N`) at or past "
            "it, `decide_delegation` advises inline, reason `depth_cap`, if the parent may do the work at the bar, else "
            "refuses (`DESIGN.md` 13.5).")
SECTION_V1_761, WITHOUT_LATER_V1_761 = 26_724, 18_426


def capped(files, cap):
    """Rewrite the fixture's tasks file with the task's `max_delegation_depth` set to `cap`."""
    task = dataclasses.asdict(plain_router().tasks[TASK])
    task["max_delegation_depth"] = cap
    files["tasks"].write_text(json.dumps({"tasks": [task]}), encoding="utf-8")
    return files


def router_at(cap):
    """The fixture's router with the task's cap set, for the API's decision."""
    plain = plain_router()
    task = dataclasses.replace(plain.tasks[TASK], max_delegation_depth=cap)
    return Router(plain.registry, {TASK: task}, plain.stats)


def run(capsys, args):
    code = main(args)
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def text_lines(out):
    return dict(line.split(":", 1) for line in out.splitlines())


# --- 13.7 v1.762: under the cap and with no cap the decision is the uncapped one, with its depth ----------------------

@pytest.mark.parametrize("cap,depth", [(None, 0), (None, 3), (2, 0), (2, 1)])
def test_under_the_cap_or_with_none_the_depth_reaches_the_api_and_moves_nothing_else(delegate_files, capsys, cap, depth):
    files = capped(delegate_files, cap)
    code, out, err = run(capsys, delegate_args(files, "--json", "--depth", str(depth)))
    assert (code, err) == (0, "")
    got = json.loads(out)
    assert got == decide(router_at(cap), "fiction/best", depth=depth).to_dict()
    assert list(got)[-1] == "depth" and got["depth"] == depth
    plain = decide(plain_router(), "fiction/best").to_dict()
    assert {k: v for k, v in got.items() if k != "depth"} == plain
    assert (got["mode"], got["model"], got["reason"]) == ("delegate", "fiction/mid", "delegate_cheaper")


@pytest.mark.parametrize("cap,depth", [(None, 0), (2, 1)])
def test_the_text_output_gains_a_ninth_line_depth_after_delegate_quality_lb(delegate_files, capsys, cap, depth):
    files = capped(delegate_files, cap)
    code, without, _ = run(capsys, delegate_args(files))
    assert code == 0 and [line.split(":", 1)[0] for line in without.splitlines()] == TEXT_KEYS
    code, out, err = run(capsys, delegate_args(files, "--depth", str(depth)))
    assert (code, err) == (0, "")
    assert [line.split(":", 1)[0] for line in out.splitlines()] == TEXT_KEYS + ["depth"]
    # the key, a colon and spaces to the value's column, as the eight lines do
    assert out == without + f"depth:               {depth}\n"
    assert len("depth:               ") == len("delegate_quality_lb: ")


# --- 13.5 v1.691 on the command line: at or past the cap ------------------------------------------------------------

@pytest.mark.parametrize("cap,depth", [(0, 0), (2, 2), (2, 5)])
def test_at_or_past_the_cap_a_parent_that_clears_works_inline_with_depth_cap(delegate_files, capsys, cap, depth):
    files = capped(delegate_files, cap)
    code, out, err = run(capsys, delegate_args(files, "--json", "--depth", str(depth)))
    assert (code, err) == (0, "")
    got = json.loads(out)
    assert got == decide(router_at(cap), "fiction/best", depth=depth).to_dict()
    assert (got["mode"], got["model"], got["reason"], got["below_bar"]) == ("inline", "fiction/best", "depth_cap", False)
    assert got["depth"] == depth
    # the delegate's select, both costs and both bounds are the uncapped ones (13.5 v1.691)
    plain = decide(plain_router(), "fiction/best").to_dict()
    for key in ("inline_allowed", "inline_cost_usd", "delegate_cost_usd", "parent_quality_lb", "delegate_quality_lb",
                "route"):
        assert got[key] == plain[key], key
    code, out, _ = run(capsys, delegate_args(files, "--depth", str(depth)))
    lines = text_lines(out)
    assert code == 0 and [k for k in lines] == TEXT_KEYS + ["depth"]
    assert (lines["mode"].strip(), lines["reason"].strip(), lines["below_bar"].strip()) == ("inline", "depth_cap", "false")
    assert (lines["inline_cost_usd"].strip(), lines["delegate_cost_usd"].strip()) == ("0.255000", "0.020900")
    assert lines["depth"].strip() == str(depth)


def test_at_the_cap_a_parent_under_the_bar_exits_three_naming_depth_cap(delegate_files, capsys):
    files = capped(delegate_files, 1)
    code, out, err = run(capsys, delegate_args(files, "--depth", "0", parent="fiction/cheap"))
    assert code == 0 and text_lines(out)["reason"].strip() == "parent_below_bar"
    code, out, err = run(capsys, delegate_args(files, "--depth", "1", parent="fiction/cheap"))
    assert code == 3 and out == ""
    lines = err.splitlines()
    assert lines[0] == ("error: no way to do task 'review' (depth_cap): depth 1 is at or past the task's "
                        "max_delegation_depth 1, and the parent may not do it inline at the bar")
    # the API's refusal, and the delegate's candidate table after it, as on every exit 3 of the command
    with pytest.raises(NoModelClearsBar) as refused:
        decide(router_at(1), "fiction/cheap", depth=1)
    assert lines[0] == f"error: {refused.value}"
    assert "\n".join(lines[1:]).startswith(_candidate_table(refused.value.candidates))
    assert [c.model_id for c in refused.value.candidates if c.model_id == "fiction/mid"] == ["fiction/mid"]


def test_without_depth_every_output_keeps_its_bytes_a_cap_read_at_depth_0_included(delegate_files, capsys):
    files = capped(delegate_files, None)
    for flag in ((), ("--json",)):
        code, out, _ = run(capsys, delegate_args(files, *flag))
        assert code == 0 and "depth" not in out
    assert json.loads(run(capsys, delegate_args(files, "--json"))[1]) == decide(plain_router(), "fiction/best").to_dict()
    # a cap of 0 binds at the depth None counts as, and no depth line or key is printed
    files = capped(delegate_files, 0)
    code, out, _ = run(capsys, delegate_args(files))
    assert code == 0 and [line.split(":", 1)[0] for line in out.splitlines()] == TEXT_KEYS
    assert text_lines(out)["reason"].strip() == "depth_cap"
    got = json.loads(run(capsys, delegate_args(files, "--json"))[1])
    assert "depth" not in got and got == decide(router_at(0), "fiction/best").to_dict()


# --- 13.7 v1.762: a bad depth is a usage error before any file is read ----------------------------------------------

@pytest.mark.parametrize("value", ["-1", "x", "1.5", "", "nan"])
def test_a_bad_depth_exits_two_with_one_error_line_before_any_file_is_read(tmp_path, capsys, value):
    missing = {"registry": tmp_path / "none.json", "tasks": tmp_path / "none-tasks.json",
               "stats": tmp_path / "none-stats.json", "priors": tmp_path / "none-priors.json"}
    code, out, err = run(capsys, delegate_args(missing, "--depth", value))
    lines = err.splitlines()
    assert code == 2 and out == ""
    assert lines[0].startswith("usage: ")
    assert sum(line.startswith("error: ") for line in lines) == 1
    assert lines[-1] == f"error: argument --depth: must be an integer >= 0, got {value!r}"
    # a good depth on the same missing files fails on the registry, so the depth was checked first
    code, _, err = run(capsys, delegate_args(missing, "--depth", "0"))
    assert code == 2 and "--depth" not in err and "none.json" in err


def test_the_help_names_the_option_and_the_task_key(capsys):
    with pytest.raises(SystemExit) as raised:
        main(["delegate", "--help"])
    assert raised.value.code == 0
    out = capsys.readouterr().out
    assert "--depth N" in out and "max_delegation_depth" in out


# --- 5.2 v1.762: README's paragraph -----------------------------------------------------------------------------------

def test_readme_states_the_cap_once_between_the_pair_and_follow_paragraphs():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    found = paragraphs(text, PRODUCTION)
    assert text.count(SENTENCE) == 1 and found.count(SENTENCE) == 1 and SENTENCE.startswith(DEPTH_LEAD)
    at = found.index(SENTENCE)
    assert found[at - 1].startswith(PAIR_LEAD) and found[at + 1].startswith(FOLLOW_LEAD)
    assert len(SENTENCE.encode("utf-8")) == 243 and ADDED_V1_762 == 245
    assert SENTENCE.isascii() and "\u2014" not in SENTENCE and "\u2013" not in SENTENCE and "v1." not in SENTENCE
    for name in ('`"max_delegation_depth"`', "`depth=N`", "`delegate --depth N`", "`decide_delegation`", "`depth_cap`"):
        assert SENTENCE.count(name) == 1, name
    # from v1.771 (row BATCH1g) the paragraph on a batchable task is the fifteenth entry, and from v1.804
    # (row BUDGET2d2) the one on rate limits the sixteenth
    assert LATER[-3] == (DEPTH_LEAD, ADDED_V1_762) and LATER[-2] == (BATCH_LEAD, ADDED_V1_771) and len(LATER) == 16


def test_the_section_takes_the_paragraph_under_its_cap_and_less_later_keeps_its_bytes():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    # from v1.765 (row BATCH1a) with v1.764's package line, which without_v1_762 puts back too, and from v1.771
    # (row BATCH1g) less the paragraph on a batchable task, which without_v1_765 takes out
    before = without_v1_765(text).replace(SENTENCE + "\n\n", "", 1)
    assert before != text
    # v1.820 (row DOC67): GROWN_V1_820, its restated rate-limit paragraph (tests/test_rate_limit_readme_v1_820.py)
    # v1.850 (row DOC70): ADDED_V1_850, its health-rule paragraph (tests/test_health_readme.py)
    # v1.851 (row T115): GROWN_V1_851, its two restated paragraphs (tests/test_health_readme_v1_851.py)
    # v1.852 (row T116): GROWN_V1_852, its two restated clauses (tests/test_health_readme_v1_852.py)
    # v1.869 (row DOC72): GROWN_V1_869, its five trimmed paragraphs (tests/test_readme_room_v1_869.py)
    # v1.870 (row DOC73): ADDED_V1_870, its sentence on the request-limit replays (tests/test_readme_rate_limit_replays_v1_870.py)
    # v1.872 (row DOC76): ADDED_V1_872, its words on a 503's close (tests/test_readme_503_close_v1_872.py)
    # v1.875 (row BUDGET7b): ADDED_V1_875, its words on a limiter of your own (tests/test_readme_limiter_v1_875.py)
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
    assert size(text, PRODUCTION) - GROWN_V1_820 - ADDED_V1_850 - GROWN_V1_851 - GROWN_V1_852 - GROWN_V1_869 - ADDED_V1_870 - ADDED_V1_872 - ADDED_V1_875 - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 == SECTION_V1_761 + ADDED_V1_762 + ADDED_V1_771 + ADDED_V1_804 == 28_809 <= PRODUCTION_CAP_V1_629 == 30_000
    assert size(before, PRODUCTION) == SECTION_V1_761
    assert without_v1_762(text) == before  # review iter-634 should-fix 1: v1.761's README, byte for byte
    assert hashlib.sha256(before.encode("utf-8")).hexdigest() == README_SHA256_V1_761
    # v1.820 (row DOC67): GROWN_V1_820, its restated rate-limit paragraph (tests/test_rate_limit_readme_v1_820.py)
    # v1.850 (row DOC70): ADDED_V1_850, its health-rule paragraph (tests/test_health_readme.py)
    # v1.851 (row T115): GROWN_V1_851, its two restated paragraphs (tests/test_health_readme_v1_851.py)
    # v1.852 (row T116): GROWN_V1_852, its two restated clauses (tests/test_health_readme_v1_852.py)
    # v1.869 (row DOC72): GROWN_V1_869, its five trimmed paragraphs (tests/test_readme_room_v1_869.py)
    # v1.870 (row DOC73): ADDED_V1_870, its sentence on the request-limit replays (tests/test_readme_rate_limit_replays_v1_870.py)
    # v1.872 (row DOC76): ADDED_V1_872, its words on a 503's close (tests/test_readme_503_close_v1_872.py)
    # v1.875 (row BUDGET7b): ADDED_V1_875, its words on a limiter of your own (tests/test_readme_limiter_v1_875.py)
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
    assert PRODUCTION_CAP_V1_629 - size(text, PRODUCTION) + GROWN_V1_820 + ADDED_V1_850 + GROWN_V1_851 + GROWN_V1_852 + GROWN_V1_869 + ADDED_V1_870 + ADDED_V1_872 + ADDED_V1_875 + ADDED_V1_885 + GROWN_V1_886 + GROWN_V1_887 + GROWN_V1_888 + GROWN_V1_898 + GROWN_V1_902 + GROWN_V1_907 + GROWN_V1_909 + GROWN_V1_927 + GROWN_V1_928 + GROWN_V1_953 + GROWN_V1_956 + GROWN_V1_1010 + GROWN_V1_1023 + GROWN_V1_1032 + GROWN_V1_1035 == 1_191 and cap_problems(text, PRODUCTION_CAP, PRODUCTION) == []  # 3,031 until v1.771, 2,397 until v1.804
    assert size(without_later(text), PRODUCTION) == WITHOUT_LATER_V1_761 == 18_426


# --- the spec and the changelog -------------------------------------------------------------------------------------

def test_design_states_v1_762_in_13_5_13_7_and_5_2_and_the_changelog_once():
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    five = design[design.index("\n### 13.5 "):design.index("\n### 13.6 ")]
    seven = design[design.index("\n### 13.7 CLI\n"):design.index("\n### 13.8 ")]
    two = design[design.index("\n### 5.2 "):design.index("\n### 5.3 ")]
    assert five.count("Not in this version: a `--depth` option of `model-routing delegate` (13.7) and a README sentence, "
                      "both from v1.762 below, and a depth key in a 13.9 point, which v1.762 leaves out\n") == 1
    assert "a depth key in a 13.9 point and a README sentence" not in design
    [mine] = [line for line in five.splitlines() if line.startswith("- v1.762 (row DEL3a; 13.7 and 5.2 v1.762): ")]
    for kept in ("A 13.9 point still takes no depth key", "`rg max_delegation_depth evidence` finds none",
                 "so a key would change no committed cell", "Rows 1 to 7 and the cap decide as at v1.761"):
        assert mine.count(kept) == 1, kept
    assert "[--exclude MODEL ...] [--policy FILE] [--depth N] [--registry PATH]" in seven
    [cli] = [line for line in seven.splitlines() if line.startswith("- v1.762 `--depth N` (row DEL3a; ")]
    # from v1.763 (row DEL4) the cache-count bullet and its Tests sub-bullet end 13.7, so v1.762's is third last
    assert seven.rstrip("\n").splitlines()[-3] == cli
    for kept in ("checked as the arguments are parsed, so before any file is read",
                 "With it the eight lines gain a ninth, `depth`, the integer, after `delegate_quality_lb`",
                 "without it every output is v1.761's bytes, a task's cap read at depth 0 included",
                 "the command exits 3 with the `depth_cap` message"):
        assert cli.count(kept) == 1, kept
    [readme] = [line for line in two.splitlines() if line.startswith("- v1.762 README depth cap (row DEL3a; ")]
    assert two.splitlines()[two.splitlines().index(readme) - 1].startswith("- v1.760 README current refusal (row CHAIN9; ")
    for kept in ("gains one paragraph of 243 bytes", "right after the one on routing a delegating harness's pair (v1.680)",
                 "The paragraph and its blank line, 245 bytes, are the fourteenth entry",
                 "so the section is 26,969 bytes by the 12.8 measure, 3,031 under v1.629's 30,000-byte cap",
                 "the section less `LATER` stays 18,426"):
        assert readme.count(kept) == 1, kept
    for line in (mine, cli, readme):
        assert line.isascii() and len(line.encode("utf-8")) <= 6_000
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").rstrip("\n").splitlines()
    [entry] = [line for line in changelog if line.startswith("- v1.762 (")]
    assert entry.startswith("- v1.762 (2026-12-01): spec, code, docs and tests (5.2, 13, row DEL3a). ")
    assert len(entry.encode("utf-8")) <= 600
    status = design.splitlines()[2]
    # at v1.763 (row DEL4) its clause was second, right after v1.763's; v1.764, v1.765 and v1.766 each put theirs above it;
    # at v1.766 (row DOC63) it ended the line, and from v1.767 (row BATCH1b) it has left it for CHANGELOG.md alone;
    # from v1.768 (row BATCH1d) v1.764's clause (row T65) ended the line
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")
    assert "v1.762, spec, code, docs and tests: " not in status and "; v1.761, " not in status
    assert status.endswith("(row PROMCOMB1); earlier versions are in CHANGELOG.md)")
