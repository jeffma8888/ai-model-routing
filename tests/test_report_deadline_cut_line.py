"""DESIGN 10 v1.894 (row DEADLINE4): `model-routing report` prints the calls a whole-call deadline cut, per task.

From v1.892 `report(records, ..., deadline_cut=True)` counts them (8.3 v1.892), but the CLI's `report` still dropped
deadline records, so a team that reads its log with no Python saw nothing of them. From v1.894 the text table is
followed, when the logs hold a deadline record whose `deadline_event` is `cut`, by one `deadline_cut_calls by task:`
line, after v1.815's `rate_limited_calls by task:` line when both print. A log with no such record prints v1.893's
bytes, and `--json`, `--opportunities` and `--delegation` print no such line. Committed ahead of the code (v1.894 red
commit), except the sort-order test and the second half of the two-log test, which row T136 added after the code:
every test below that reads the line fails on v1.893.
"""

import hashlib

import pytest

from model_routing import RateLimited, report
from test_deadline_records import marks
from test_executor_deadline import Ticking
from test_executor_deadline_raises import _limited
from test_executor_health import MESSAGES
from test_report_deadline_cut import CHANGELOG, DESIGN, NO_DASH, clean, cli, executor_log, write
from test_report_rate_limited import EXTRAS, resolved

LINE = "deadline_cut_calls by task: o 1\n"
BULLET_10 = "  - v1.894 the calls a whole-call deadline cut (row DEADLINE4, 8.3 v1.892): "


def limited_log():
    """One call of task o: f/a errors, f/b is refused by the limiter and the deadline cuts f/c (8.3 v1.892's test)."""
    executor, provider, log, _ = _limited(Ticking())
    with pytest.raises(RateLimited):
        executor.call("o", MESSAGES, deadline_s=4.5)
    return log.records


@pytest.mark.parametrize("extra", EXTRAS)
def test_the_line_follows_the_table_with_each_option(tmp_path, extra):
    records = executor_log()
    argv = resolved(extra, tmp_path)
    code, out, err = cli(["report", "--log", write(tmp_path / "mixed.jsonl", records)] + argv)
    plain = cli(["report", "--log", write(tmp_path / "clean.jsonl", clean(records))] + argv)
    assert (code, err) == (0, "") and plain[0] == 0 and plain[2] == ""
    assert out == plain[1] + LINE and "deadline" not in plain[1]


def test_the_line_names_each_task_once_in_sorted_order(tmp_path):
    code, out, err = cli(["report", "--log", write(tmp_path / "marks.jsonl", marks([]))])
    assert (code, err) == (0, "")
    assert out.splitlines()[-1] == "deadline_cut_calls by task: other 1, t 2"
    assert out.count("deadline_cut_calls") == 1  # marks' rows all cost 0.0, so `report` gives them in name order too


def test_the_sort_puts_the_tasks_in_name_order_where_report_gives_the_reverse(tmp_path):
    # task b is the executor log (cost 0.008, one cut) and task a is its call c0 twice, as a0 and a1 (cost 0.0, two
    # cuts), so `report` gives b's row first by its cost and only the sort puts a first (review iter-812 should-fix 1)
    records = executor_log()
    b = [dict(rec, task="b") for rec in records]
    a = [dict(rec, task="a", call_id=f"a{n}") for n in (0, 1) for rec in records if rec["call_id"] == "c0"]
    assert [row["group"] for row in report(b + a, by="task", deadline_cut=True)] == ["b", "a"]
    code, out, err = cli(["report", "--log", write(tmp_path / "reversed.jsonl", b + a)])
    assert (code, err) == (0, "") and out.endswith("\ndeadline_cut_calls by task: a 2, b 1\n")
    assert out.count("deadline_cut_calls") == 1


def test_two_logs_are_counted_together(tmp_path):
    records = executor_log()
    first, second = write(tmp_path / "one.jsonl", records[:2]), write(tmp_path / "two.jsonl", records[2:])
    code, out, err = cli(["report", "--log", first, "--log", second])
    assert (code, err) == (0, "") and out.endswith("\n" + LINE)
    # a cut in each of two logs, the second's calls renamed d0 to d2, counts both, as one file of both does (review
    # iter-812 nit 1: above, the one cut is in the first file)
    again = [dict(rec, call_id="d" + rec["call_id"][1:]) for rec in executor_log()]
    both = cli(["report", "--log", write(tmp_path / "a.jsonl", records), "--log", write(tmp_path / "d.jsonl", again)])
    assert both == cli(["report", "--log", write(tmp_path / "all.jsonl", records + again)])
    assert (both[0], both[2]) == (0, "") and both[1].endswith("\ndeadline_cut_calls by task: o 2\n")


def test_the_line_comes_after_the_rate_limited_line_and_a_call_is_on_both(tmp_path):
    records = limited_log()
    assert [r.get("throttle_event") or r.get("deadline_event") or r["model"] for r in records] == [
        "f/a", "refused", "cut"]
    neither = [rec for rec in records if "throttle_event" not in rec and "deadline_event" not in rec]
    for extra in ([], ["--by", "task"]):
        code, out, err = cli(["report", "--log", write(tmp_path / "both.jsonl", records)] + extra)
        plain = cli(["report", "--log", write(tmp_path / "neither.jsonl", neither)] + extra)
        assert (code, err) == (0, "") and plain[0] == 0
        assert out == plain[1] + "rate_limited_calls by task: o 1\n" + LINE
    throttle_only = [rec for rec in records if "deadline_event" not in rec]
    code, out, err = cli(["report", "--log", write(tmp_path / "throttle.jsonl", throttle_only)])
    assert out.endswith("\nrate_limited_calls by task: o 1\n") and "deadline" not in out


def test_another_deadline_event_prints_no_line(tmp_path):
    records = [dict(rec, deadline_event="lifted") if "deadline_event" in rec else rec for rec in executor_log()]
    found = cli(["report", "--log", write(tmp_path / "other.jsonl", records)])
    assert found == cli(["report", "--log", write(tmp_path / "clean.jsonl", clean(records))])
    assert found[0] == 0 and "deadline" not in found[1]


@pytest.mark.parametrize("extra", [["--json"], ["--by", "task", "--json"], ["--opportunities"],
                                   ["--opportunities", "--json"], ["--delegation"]])
def test_json_opportunities_and_delegation_print_no_line(tmp_path, extra):
    records = executor_log()
    mixed_out = cli(["report", "--log", write(tmp_path / "mixed.jsonl", records)] + extra)
    plain_out = cli(["report", "--log", write(tmp_path / "clean.jsonl", clean(records))] + extra)
    assert mixed_out == plain_out and mixed_out[0] == 0 and "deadline_cut_calls" not in mixed_out[1]


# sha256 of f"{code}\n{stdout}\n{stderr}" for each run below, `cli` on the executor log with its deadline record
# dropped (`clean`), computed with the v1.893 package (f4eaa1e) before v1.894 changed the CLI
V1_893 = [
    ([], "47b0a9ff3a5b11f76645d563dcc4adbd722ca6d0e00b947ec15821d1fbf0c37c"),
    (["--json"], "947246266a5bfd87552f099006318b4ec519b13a86c9c9b420c713de0f877445"),
    (["--by", "task"], "0d5d13e0bc68c75ff47e88406628cad1d59022d323fbc2b07a9b2c982cefb5bd"),
    (["--by", "flavor"], "34061238a2ccac448126146edb8a635f50cc81ebff7da97dbc21be0b984eee40"),
    (["--by", "task", "--cache", "--shadow", "--anomalies"],
     "0b6f5b95ff376e35e14d4d21ae8a2109b4f73487a67080701e84d631a7d87733"),
    (["--by", "family"], "e617033257ffaed0a6d61f068ba533bc3d4fa4acce508d69400c6133c3b254b5"),
    (["--opportunities"], "92bc8837323c30cf1c7ed2e2679f0f29327d0e7a10c24e0c54b00ed2aa3f037d"),
    (["--delegation"], "28a497d99511cdf8d64d828fb02bc9c612a9d55cd20cc6e85179303e9c01120e"),
]


@pytest.mark.parametrize("extra, digest", V1_893)
def test_a_log_without_deadline_records_keeps_its_v1_893_bytes(tmp_path, extra, digest):
    code, out, err = cli(["report", "--log", write(tmp_path / "clean.jsonl", clean(executor_log()))] + extra)
    assert hashlib.sha256(f"{code}\n{out}\n{err}".encode()).hexdigest() == digest
    assert "deadline_cut_calls" not in out


# --- the docs ------------------------------------------------------------------------------------------------------

def test_10_states_the_line_after_v1_815_s_sub_bullet():
    design = DESIGN.read_text(encoding="utf-8")
    ten = design[design.index("## 10. "):design.index("## 11. ")]
    lines = ten.split("\n")
    [line] = [x for x in lines if x.startswith(BULLET_10)]
    at = lines.index(line)
    assert lines[at - 1].startswith("  - v1.815 the calls the rate limiter ended (row BUDGET4, part BUDGET4c, ")
    # from v1.926 (row DEL1ic1) v1.926's `--sides` sub-bullet follows this one and ends the report bullet
    assert lines[at + 1].startswith("  - v1.926 `report --log PATH --sides` (row DEL1ic, part DEL1ic1, ")
    # from v1.939 (row REC3) v1.939's sub-bullet follows v1.926's and ends the report bullet
    assert lines[at + 2].startswith("  - v1.939 the log file and line of a record `report` refuses (row REC3, ")
    assert lines[at + 3].startswith("- v1.612 `pairs --log PATH --out FILE ")
    for clause in ("deadline record whose `deadline_event` is `cut` (8.1 v1.878), the text table is followed by one "
                   "line",
                   "`deadline_cut_calls by task: <task> <n>, <task> <n>`, each task with such a record once, in "
                   "sorted order, `<n>` its `deadline_cut_calls` in `report(records, by=\"task\", deadline_cut=True)`",
                   "When v1.815's `rate_limited_calls by task:` line prints too, this line comes right after it",
                   "Logs holding no such record print v1.893's bytes, so every README transcript is unchanged",
                   "`--json`, `--opportunities` and `--delegation` print no such line",
                   "no option is added",
                   "Tests (tests/test_report_deadline_cut_line.py)"):
        assert line.count(clause) == 1, clause
    assert design.count(BULLET_10) == 1
    assert "- `report --log PATH [--by KEY] [--json] [--audits PATH] [--cache] [--shadow] [--anomalies] " \
           "[--current-prices REGISTRY] [--sides]`\n" in design  # the synopsis keeps its options; [--sides] from v1.926 (row DEL1ic1)
    assert line.isascii() and not any(d in line for d in NO_DASH)


def test_8_3_v1_892_s_tests_and_limits_point_to_v1_894():
    design = DESIGN.read_text(encoding="utf-8")
    eight3 = design[design.index("### 8.3 "):design.index("## 9. ")]
    lines = eight3.split("\n")
    [tests] = [x for x in lines if x.startswith("  - Tests (tests/test_report_deadline_cut.py): ")]
    assert tests.count("a record that comes twice and a `call_id` that is a JSON array or object (the object named at "
                       "v1.894, review iter-809 nit 3); the key's place") == 1
    assert tests.count("to the v1.891 package's (from v1.894 a text table's output is that output followed by a "
                       "`deadline_cut_calls by task:` line, 10 v1.894; pointer added at v1.894, row DEADLINE4); and "
                       "the spec, CHANGELOG and Status lines.") == 1
    [limits] = [x for x in lines if x.startswith("  - Not in this version: a line in the CLI's `report` output, ")]
    assert limits.count("so it prints v1.891's bytes for every log (from v1.894 a text table is followed by a "
                        "`deadline_cut_calls by task:` line, 10 v1.894; pointer added at v1.894, row DEADLINE4); a "
                        "count per entry cut") == 1
    assert tests.isascii() and limits.isascii()


def test_the_changelog_holds_v1_894_before_v1_895_and_its_clause_left_the_status_line():
    # named ..._and_its_clause_ends_the_status_line until v1.899 (row DEADLINE6), whose line follows v1.898's and
    # whose clause leads, pushing this one off
    # named ..._and_its_clause_comes_fourth until v1.898 (row DOC82), whose line follows v1.897's and whose
    # clause leads, pushing v1.893's off
    # named ..._and_its_clause_comes_third until v1.897 (row DOC81), whose line follows v1.896's and whose
    # clause leads
    # named ..._and_its_clause_comes_second until v1.896 (row DEADLINE5), whose line follows v1.895's and whose
    # clause leads
    # named test_the_changelog_ends_with_v1_894_and_the_status_line_leads_with_it until v1.895 (row DOC80),
    # whose line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-311]  # from v1.903 (row DOC49)
    assert last.startswith("- v1.894 (2026-12-10): spec, code and tests (8.3, 10, row DEADLINE4, review iter-809 nit "
                           "3). `model-routing report` follows its text table")
    assert last.count("after v1.815's `rate_limited_calls by task:` line when both print") == 1
    assert last.isascii() and len(last.encode("utf-8")) <= 600 and not any(d in last for d in NO_DASH)
    assert sum(line.startswith("- v1.894 ") for line in changelog) == 1
    assert changelog[-312].startswith("- v1.893 (2026-12-10): ")
    assert changelog[-310].startswith("- v1.895 (2026-12-10): ")  # from v1.895 (row DOC80)
    assert changelog[-309].startswith("- v1.896 (2026-12-10): ")  # from v1.896 (row DEADLINE5)
    assert changelog[-308].startswith("- v1.897 (2026-12-10): ")  # from v1.897 (row DOC81)
    assert changelog[-307].startswith("- v1.898 (2026-12-10): ")  # from v1.898 (row DOC82)
    assert changelog[-306].startswith("- v1.899 (2026-12-10): ")  # from v1.899 (row DEADLINE6)
    assert changelog[-305].startswith("- v1.900 (2026-12-10): ")  # from v1.900 (row DEADLINE6b)
    assert changelog[-304].startswith("- v1.901 (2026-12-10): ")  # from v1.901 (row DEADLINE7)
    assert changelog[-303].startswith("- v1.902 (2026-12-11): ")  # from v1.902 (row DOC83)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # from v1.913 (row ENSEMBLE2), whose clause leads
    assert status.count("(row CL1); v1.1203, spec, code and tests: ") == 1  # v1.1203's second
    assert status.count("(row CAL2); v1.1202, spec, code and tests: ") == 1  # v1.1202's third
    assert status.count("(row REG4); v1.1201, spec, code and tests: ") == 1  # v1.1201's fourth
    assert status.count("(row SESS4); v1.1200, spec, code and tests: ") == 1  # v1.1200's fifth
    assert "; v1.1199, " not in status and "(row RL2)" not in status  # from v1.1204 (row CL1)
    assert "; v1.1198, " not in status and "(row PROMCOMB1)" not in status  # from v1.1203 (row CAL2)
    assert "; v1.1197, " not in status and "(row PROMEX1)" not in status  # from v1.1202 (row REG4)
    assert "; v1.1196, " not in status and "(row WFSTEP1)" not in status  # from v1.1201 (row SESS4)
    assert "; v1.1195, " not in status and "(row RL1)" not in status  # from v1.1200 (row STATSKEY1)
    assert "; v1.1194, " not in status and "(row EXCL2)" not in status  # from v1.1199 (row RL2)
    assert "; v1.1193, " not in status and "(row REG2)" not in status  # from v1.1198 (row PROMCOMB1)
    assert "; v1.1192, " not in status and "(row IDX3)" not in status  # from v1.1197 (row PROMEX1)
    assert "; v1.1191, " not in status and "(row IDX2)" not in status  # from v1.1196 (row WFSTEP1)
    assert "; v1.1190, " not in status and "(row IDX1)" not in status  # from v1.1195 (row RL1)
    assert "; v1.1189, " not in status and "(row PROV1)" not in status  # from v1.1194 (row EXCL2)
    assert "; v1.1188, " not in status and "(row PAIRTOK4)" not in status  # from v1.1193 (row REG2)
    assert "; v1.1187, " not in status and "(row COMPTOK2)" not in status  # from v1.1192 (row IDX3)
    assert "; v1.1186, " not in status and "(row PAIRTOK1)" not in status  # from v1.1191 (row IDX2)
    assert "; v1.1185, " not in status and "(row COMPTOK1)" not in status  # from v1.1190 (row IDX1)
    assert "; v1.1184, " not in status and "(row RW3)" not in status  # from v1.1189 (row PROV1)
    assert "; v1.1183, " not in status and "(row SHOWN13)" not in status  # from v1.1188 (row PAIRTOK4)
    assert "; v1.1182, " not in status and "(row SHOWN12)" not in status  # from v1.1187 (row COMPTOK2)
    assert "; v1.1181, " not in status and "(row SHOWN11)" not in status  # from v1.1186 (row PAIRTOK1)
    assert "; v1.1180, " not in status and "(row SHOWN4)" not in status  # from v1.1185 (row COMPTOK1)
    assert "; v1.1179, " not in status and "(row SHOWN3)" not in status  # from v1.1184 (row RW3)
    assert "; v1.1178, " not in status and "(row SHOWN2)" not in status  # from v1.1183 (row SHOWN13)
    assert "; v1.1177, " not in status and "(row OVF1)" not in status  # from v1.1182 (row SHOWN12)
    assert "; v1.1176, " not in status and "(row EST2)" not in status  # from v1.1181 (row SHOWN11)
    assert "; v1.1175, " not in status and "(row PAIRC1)" not in status  # from v1.1180 (row SHOWN4)
    assert "; v1.1174, " not in status and "(row DELOVF4)" not in status  # from v1.1179 (row SHOWN3)
    assert "; v1.1173, " not in status and "(row DELOVF3)" not in status  # from v1.1178 (row SHOWN2)
    assert "; v1.1172, " not in status and "(row DELOVF2)" not in status  # from v1.1177 (row OVF1)
    assert "; v1.1171, " not in status and "(row PROCOVF1)" not in status  # from v1.1176 (row EST2)
    assert "; v1.1170, " not in status and "(row WFOVF1)" not in status  # from v1.1175 (row PAIRC1)
    assert "; v1.1169, " not in status and "(row PRTDIG1)" not in status  # from v1.1174 (row DELOVF4)
    assert "; v1.1168, " not in status and "(row BRFST1)" not in status  # from v1.1173 (row DELOVF3)
    assert "; v1.1167, " not in status and "(row DELOVF1)" not in status  # from v1.1172 (row DELOVF2)
    assert "; v1.1166, " not in status and "(row CALTOK1)" not in status  # from v1.1171 (row PROCOVF1)
    assert "; v1.1165, " not in status and "(row STTOK2)" not in status  # from v1.1170 (row WFOVF1)
    assert "; v1.1164, " not in status and "(row STTOK1)" not in status  # from v1.1169 (row PRTDIG1)
    assert "; v1.1163, " not in status and "(row STCNT3)" not in status  # from v1.1168 (row BRFST1)
    assert "; v1.1162, " not in status and "(row STCNT2)" not in status  # from v1.1167 (row DELOVF1)
    assert "; v1.1161, " not in status and "(row STCNT1)" not in status  # from v1.1166 (row CALTOK1)
    assert "; v1.1160, " not in status and "(row EVTOK1)" not in status  # from v1.1165 (row STTOK2)
    assert "; v1.1159, " not in status and "(row OUTC2)" not in status  # from v1.1164 (row STTOK1)
    assert "; v1.1158, " not in status and "(row WIL1)" not in status  # from v1.1163 (row STCNT3)
    assert "; v1.1157, " not in status and "(row DELEV1)" not in status  # from v1.1162 (row STCNT2)
    assert "; v1.1156, " not in status and "(row TASKTOK1)" not in status  # from v1.1161 (row STCNT1)
    assert "; v1.1155, " not in status and "(row TIER1)" not in status  # from v1.1160 (row EVTOK1)
    assert "; v1.1154, " not in status and "(row RW2b)" not in status  # from v1.1159 (row OUTC2)
    assert "; v1.1153, " not in status and "(row RW2a)" not in status  # from v1.1158 (row WIL1)
    assert "; v1.1152, " not in status and "(row RW2)" not in status  # from v1.1157 (row DELEV1)
    assert "; v1.1151, " not in status and "(row TASK5a)" not in status  # from v1.1156 (row TASKTOK1)
    assert "; v1.1150, " not in status and "(row TASK5)" not in status  # from v1.1155 (row TIER1)
    assert "; v1.1149, " not in status and "(row SPLIT1a)" not in status  # from v1.1154 (row RW2b)
    assert "; v1.1148, " not in status and "(row CI38i)" not in status  # from v1.1153 (row RW2a)
    assert "; v1.1147, " not in status and "(row CI38h)" not in status  # from v1.1152 (row RW2)
    assert "; v1.1146, " not in status and "(row SPLIT1)" not in status  # from v1.1151 (row TASK5a)
    assert "; v1.1145, " not in status and "(row EST1a)" not in status  # from v1.1150 (row TASK5)
    assert "; v1.1144, " not in status and "(row EST1)" not in status  # from v1.1149 (row SPLIT1a)
    assert "; v1.1143, " not in status and "(row OUTC1)" not in status  # from v1.1148 (row CI38i)
    assert "; v1.1142, " not in status and "(row CI38g)" not in status  # from v1.1147 (row CI38h)
    assert "; v1.1141, " not in status and "(row CI38f)" not in status  # from v1.1146 (row SPLIT1)
    assert "; v1.1140, " not in status and "(row REPBY1)" not in status  # from v1.1145 (row EST1a)
    assert "; v1.1139, " not in status and "(row ITEMS1)" not in status  # from v1.1144 (row EST1)
    assert "; v1.1138, " not in status and "(row BUDF1)" not in status  # from v1.1143 (row OUTC1)
    assert "; v1.1137, " not in status and "(row JSON6)" not in status  # from v1.1142 (row CI38g)
    assert "; v1.1136, " not in status and "(row TASK4)" not in status  # from v1.1141 (row CI38f)
    assert "; v1.1135, " not in status and "(row TASK3)" not in status  # from v1.1140 (row REPBY1)
    assert "; v1.1134, " not in status and "(row BUD4)" not in status  # from v1.1139 (row ITEMS1)
    assert "; v1.1133, " not in status and "(row STKEY3)" not in status  # from v1.1138 (row BUDF1)
    assert "; v1.1132, " not in status and "(row STKEY2)" not in status  # from v1.1137 (row JSON6)
    assert "; v1.1131, " not in status and "(row BUD3)" not in status  # from v1.1136 (row TASK4)
    assert "; v1.1130, " not in status and "(row CI38e)" not in status  # from v1.1135 (row TASK3)
    assert "; v1.1129, " not in status and "(row CI38d)" not in status  # from v1.1134 (row BUD4)
    assert "; v1.1128, " not in status and "(row SCOPE3)" not in status  # from v1.1133 (row STKEY3)
    assert "; v1.1127, " not in status and "(row CASC1)" not in status  # from v1.1132 (row STKEY2)
    assert "; v1.1126, " not in status and "(row PRIOR1)" not in status  # from v1.1131 (row BUD3)
    assert "; v1.1125, " not in status and "(row PRIOR2)" not in status  # from v1.1130 (row CI38e)
    assert "; v1.1124, " not in status and "(row WF1)" not in status  # from v1.1129 (row CI38d)
    assert "; v1.1123, " not in status and "(row SHADOW1)" not in status  # from v1.1128 (row SCOPE3)
    assert "; v1.1122, " not in status and "(row POL3)" not in status  # from v1.1127 (row CASC1)
    assert "; v1.1121, " not in status and "(row FAM1b)" not in status  # from v1.1126 (row PRIOR1)
    assert "; v1.1120, " not in status and "(row HEALTH4)" not in status  # from v1.1125 (row PRIOR2)
    assert "; v1.1119, " not in status and "(row SCOPE2)" not in status  # from v1.1124 (row WF1)
    assert "; v1.1118, " not in status and "(row SLICE4)" not in status  # from v1.1123 (row SHADOW1)
    assert "; v1.1117, " not in status and "(row SLICE3)" not in status  # from v1.1122 (row POL3)
    assert "; v1.1116, " not in status and "(row CI38c)" not in status  # from v1.1121 (row FAM1b)
    assert "; v1.1115, " not in status and "(row SLICE2)" not in status  # from v1.1120 (row HEALTH4)
    assert "; v1.1114, " not in status and "(row SLICE1)" not in status  # from v1.1119 (row SCOPE2)
    assert "; v1.1113, " not in status and "(row HEALTH3f)" not in status  # from v1.1118 (row SLICE4)
    assert "; v1.1112, " not in status and "(row TASKN2a)" not in status  # from v1.1117 (row SLICE3)
    assert "; v1.1111, " not in status and "(row TASKN3)" not in status  # from v1.1116 (row CI38c)
    assert "; v1.1110, " not in status and "(row TASKN2)" not in status  # from v1.1115 (row SLICE2)
    assert "; v1.1109, " not in status and "(row BUD2)" not in status  # from v1.1114 (row SLICE1)
    assert "; v1.1108, " not in status and "(row BUD1)" not in status  # from v1.1113 (row HEALTH3f)
    assert "; v1.1107, " not in status and "(row CI38a)" not in status  # from v1.1112 (row TASKN2a)
    assert "; v1.1106, " not in status and "(row TASKN1)" not in status  # from v1.1111 (row TASKN3)
    assert "; v1.1105, " not in status and "(row HEALTH3d)" not in status  # from v1.1110 (row TASKN2)
    assert "; v1.1104, " not in status and "(row HEALTH3c)" not in status  # from v1.1109 (row BUD2)
    assert "; v1.1103, " not in status and "(row HEALTH3)" not in status  # from v1.1108 (row BUD1)
    assert "; v1.1102, " not in status and "(row STKEY1a)" not in status  # from v1.1107 (row CI38a)
    assert "; v1.1101, " not in status and "(row CAL3d)" not in status  # from v1.1106 (row TASKN1)
    assert "; v1.1100, " not in status and "(row FAM1)" not in status  # from v1.1105 (row HEALTH3d)
    assert "; v1.1099, " not in status and "(row FAMEX1)" not in status  # from v1.1104 (row HEALTH3c)
    assert "; v1.1098, " not in status and "(row CAL3c)" not in status  # from v1.1103 (row HEALTH3)
    assert "; v1.1097, " not in status and "(row MSG1d)" not in status  # from v1.1102 (row STKEY1a)
    assert "; v1.1096, " not in status and "(row EXEC3b)" not in status  # from v1.1101 (row CAL3d)
    assert "; v1.1095, " not in status and "(row STKEY1)" not in status  # from v1.1100 (row FAM1)
    assert "; v1.1094, " not in status and "(row JSONV1b)" not in status  # from v1.1099 (row FAMEX1)
    assert "; v1.1093, " not in status and "(row JSONV1a)" not in status  # from v1.1098 (row CAL3c)
    assert "; v1.1092, " not in status and "(row JSONV1)" not in status  # from v1.1097 (row MSG1d)
    assert "; v1.1091, " not in status and "(row EXCL1)" not in status  # from v1.1096 (row EXEC3b)
    assert "; v1.1090, " not in status and "(row EXEC3a)" not in status  # from v1.1095 (row STKEY1)
    assert "; v1.1089, " not in status and "(row EXEC3)" not in status  # from v1.1094 (row JSONV1b)
    assert "; v1.1088, " not in status and "(row EXEC2)" not in status  # from v1.1093 (row JSONV1a)
    assert "; v1.1087, " not in status and "(row EXEC1b)" not in status  # from v1.1092 (row JSONV1)
    assert "; v1.1086, " not in status and "(row EXEC1a)" not in status  # from v1.1091 (row EXCL1)
    assert "; v1.1085, " not in status and "(row EXEC1)" not in status  # from v1.1090 (row EXEC3a)
    assert "; v1.1084, " not in status and "(row ROUTER1b)" not in status  # from v1.1089 (row EXEC3)
    assert "; v1.1083, " not in status and "(row ROUTER1a)" not in status  # from v1.1088 (row EXEC2)
    assert "; v1.1082, " not in status and "(row ROUTER1)" not in status  # from v1.1087 (row EXEC1b)
    assert "; v1.1081, " not in status and "(row MSG1c)" not in status  # from v1.1086 (row EXEC1a)
    assert "; v1.1080, " not in status and "(row MSG1b)" not in status  # from v1.1085 (row EXEC1)
    assert "; v1.1079, " not in status and "(row MSG1a)" not in status  # from v1.1084 (row ROUTER1b)
    assert "; v1.1078, " not in status and "(row TAG1c)" not in status  # from v1.1083 (row ROUTER1a)
    assert "; v1.1077, " not in status and "(row TAG2)" not in status  # from v1.1082 (row ROUTER1)
    assert "; v1.1076, " not in status and "(row MSG1)" not in status  # from v1.1081 (row MSG1c)
    assert "; v1.1075, " not in status and "(row TAG1b)" not in status  # from v1.1080 (row MSG1b)
    assert "; v1.1074, " not in status and "(row TAG1a)" not in status  # from v1.1079 (row MSG1a)
    assert "; v1.1073, " not in status and "(row COUNT1)" not in status  # from v1.1078 (row TAG1c)
    assert "; v1.1072, " not in status and "(row CAL3a)" not in status  # from v1.1077 (row TAG2)
    assert "; v1.1071, " not in status and "(row NUM2)" not in status  # from v1.1076 (row MSG1)
    assert "; v1.1070, " not in status and "(row SAME4e)" not in status  # from v1.1075 (row TAG1b)
    assert "; v1.1069, " not in status and "(row SAME4d)" not in status  # from v1.1074 (row TAG1a)
    assert "; v1.1068, " not in status and "(row SAME4c)" not in status  # from v1.1073 (row COUNT1)
    assert "; v1.1067, " not in status and "(row SAME4b)" not in status  # from v1.1072 (row CAL3a)
    assert "; v1.1066, " not in status and "(row SAME4a)" not in status  # from v1.1071 (row NUM2)
    assert "; v1.1065, " not in status and "(row SAME4)" not in status  # from v1.1070 (row SAME4e)
    assert "; v1.1064, " not in status and "(row NUM1b)" not in status  # from v1.1069 (row SAME4d)
    assert "; v1.1063, " not in status and "(row NUM1a)" not in status  # from v1.1068 (row SAME4c)
    assert "; v1.1062, " not in status and "(row NUM1)" not in status  # from v1.1067 (row SAME4b)
    assert "; v1.1061, " not in status and "(row SAME3)" not in status  # from v1.1066 (row SAME4a)
    assert "; v1.1060, " not in status and "(row JSON5)" not in status  # from v1.1065 (row SAME4)
    assert "; v1.1059, " not in status and "(row JSON4a)" not in status  # from v1.1064 (row NUM1b)
    assert "; v1.1058, " not in status and "(row JSON4)" not in status  # from v1.1063 (row NUM1a)
    assert "; v1.1057, " not in status and "(row CI43)" not in status  # from v1.1062 (row NUM1)
    assert "; v1.1056, " not in status and "(row JSON3)" not in status  # from v1.1061 (row SAME3)
    assert "; v1.1055, " not in status and "(row SAME2)" not in status  # from v1.1060 (row JSON5)
    assert "; v1.1054, " not in status and "(row ARGS6b)" not in status  # from v1.1059 (row JSON4a)
    assert "; v1.1053, " not in status and "(row ARGS5b)" not in status  # from v1.1058 (row JSON4)
    assert "; v1.1052, " not in status and "(row ARGS5a)" not in status  # from v1.1057 (row CI43)
    assert "; v1.1051, " not in status and "(row ARGS6a)" not in status  # from v1.1056 (row JSON3)
    assert "; v1.1050, " not in status and "(row ARGS6)" not in status  # from v1.1055 (row SAME2)
    assert "; v1.1049, " not in status and "(row ARGS5)" not in status  # from v1.1054 (row ARGS6b)
    assert "; v1.1048, " not in status and "(row CAL5a)" not in status  # from v1.1053 (row ARGS5b)
    assert "; v1.1047, " not in status and "(row ARGS3b)" not in status  # from v1.1052 (row ARGS5a)
    assert "; v1.1046, " not in status and "(row OPP3a)" not in status  # from v1.1051 (row ARGS6a)
    assert "; v1.1045, " not in status and "(row ARGS4b)" not in status  # from v1.1050 (row ARGS6)
    assert "; v1.1044, " not in status and "(row ARGS4a)" not in status  # from v1.1049 (row ARGS5)
    assert "; v1.1043, " not in status and "(row ARGS4)" not in status  # from v1.1048 (row CAL5a)
    assert "; v1.1042, " not in status and "(row ARGS3a)" not in status  # from v1.1047 (row ARGS3b)
    assert "; v1.1041, " not in status and "(row DOC117)" not in status  # from v1.1046 (row OPP3a)
    assert "; v1.1040, " not in status and "(row STATS1d)" not in status  # from v1.1045 (row ARGS4b)
    assert "; v1.1039, " not in status and "(row T148)" not in status  # from v1.1044 (row ARGS4a)
    assert "; v1.1038, " not in status and "(row CAL6d)" not in status  # from v1.1043 (row ARGS4)
    assert "; v1.1037, " not in status and "(row OPP3)" not in status  # from v1.1042 (row ARGS3a)
    assert "; v1.1036, " not in status and "(row ARGS3)" not in status  # from v1.1041 (row DOC117)
    assert "; v1.1035, " not in status and "(row DOC116)" not in status  # from v1.1040 (row STATS1d)
    assert "; v1.1034, " not in status and "(row DOC115)" not in status  # from v1.1039 (row T148)
    assert "; v1.1033, " not in status and "(row DOC113)" not in status  # from v1.1038 (row CAL6d)
    assert "; v1.1032, " not in status and "(row DOC114)" not in status  # from v1.1037 (row OPP3)
    assert "; v1.1031, " not in status and "(row STATS2)" not in status  # from v1.1036 (row ARGS3)
    assert "; v1.1030, " not in status and "(row OUT5)" not in status  # from v1.1035 (row DOC116)
    assert "; v1.1029, " not in status and "(row CAL10e)" not in status  # from v1.1034 (row DOC115)
    assert "; v1.1028, " not in status and "(row ARGS2)" not in status  # from v1.1033 (row DOC113)
    assert "; v1.1027, " not in status and "(row CAL10a)" not in status  # from v1.1032 (row DOC114)
    assert "; v1.1026, " not in status and "(row CAL10d)" not in status  # from v1.1031 (row STATS2)
    assert "; v1.1025, " not in status and "(row CAL10c)" not in status  # from v1.1030 (row OUT5)
    assert "; v1.1024, " not in status and "(row CAL10b)" not in status  # from v1.1029 (row CAL10e)
    assert "; v1.1023, " not in status and "(row OUT4b)" not in status  # from v1.1028 (row ARGS2)
    assert "; v1.1022, " not in status and "(row OUT4)" not in status  # from v1.1027 (row CAL10a)
    assert "; v1.1021, " not in status and "(row OUT3)" not in status  # from v1.1026 (row CAL10d)
    assert "; v1.1020, " not in status and "(row ARGS1)" not in status  # from v1.1025 (row CAL10c)
    assert "; v1.1019, " not in status and "(row CAL9d)" not in status  # from v1.1024 (row CAL10b)
    assert "; v1.1018, " not in status and "(row CAL9c)" not in status  # from v1.1023 (row OUT4b)
    assert "; v1.1017, " not in status and "(row CAL10)" not in status  # from v1.1022 (row OUT4)
    assert "; v1.1016, " not in status and "(row CAL9b)" not in status  # from v1.1021 (row OUT3)
    assert "; v1.1015, " not in status and "(row CAL9)" not in status  # from v1.1020 (row ARGS1)
    assert "; v1.1014, " not in status and "(row CAL8b)" not in status  # from v1.1019 (row CAL9d)
    assert "; v1.1013, " not in status and "(row CAL7e)" not in status  # from v1.1018 (row CAL9c)
    assert "; v1.1012, " not in status and "(row CAL7d)" not in status  # from v1.1017 (row CAL10)
    assert "; v1.1011, " not in status and "(row CAL8a)" not in status  # from v1.1016 (row CAL9b)
    assert "; v1.1010, " not in status and "(row CAL7c)" not in status  # from v1.1015 (row CAL9)
    assert "; v1.1009, " not in status and "(row CAL7b)" not in status  # from v1.1014 (row CAL8b)
    assert "; v1.1008, " not in status and "(row CAL7)" not in status  # from v1.1013 (row CAL7e)
    assert "; v1.1007, " not in status and "(row CAL6e)" not in status  # from v1.1012 (row CAL7d)
    assert "; v1.1006, " not in status and "(row CAL8)" not in status  # from v1.1011 (row CAL8a)
    assert "; v1.1005, " not in status and "(row DOC112)" not in status  # from v1.1010 (row CAL7c)
    assert "; v1.1004, " not in status and "(row STATS1b)" not in status  # from v1.1009 (row CAL7b)
    assert "; v1.1003, " not in status and "(row CAL6b)" not in status  # from v1.1008 (row CAL7)
    assert "; v1.1002, " not in status and "(row CAL6a)" not in status  # from v1.1007 (row CAL6e)
    assert "; v1.1001, " not in status and "(row CAL6)" not in status  # from v1.1006 (row CAL8)
    assert "; v1.1000, " not in status and "(row STATS1)" not in status  # from v1.1005 (row DOC112)
    assert "; v1.999, " not in status and "(row CAL5)" not in status  # from v1.1004 (row STATS1b)
    assert "; v1.998, " not in status and "(row SAME1)" not in status  # from v1.1003 (row CAL6b)
    assert "; v1.997, " not in status and "(row CAL4a)" not in status  # from v1.1002 (row CAL6a)
    assert "; v1.996, " not in status and "(row CAL4)" not in status  # from v1.1001 (row CAL6)
    assert "; v1.995, " not in status and "(row CAL3b)" not in status  # from v1.1000 (row STATS1)
    assert "; v1.994, " not in status and "(row CAL3)" not in status  # from v1.999 (row CAL5)
    assert "; v1.993, " not in status and "(row DOC111)" not in status  # from v1.998 (row SAME1)
    assert "; v1.992, " not in status and "(row DOC110)" not in status  # from v1.997 (row CAL4a)
    assert "; v1.991, " not in status and "(row DOC109)" not in status  # from v1.996 (row CAL4)
    assert "; v1.990, " not in status and "(row CAL1)" not in status  # from v1.995 (row CAL3b)
    assert "; v1.989, " not in status and "(row DOC108)" not in status  # from v1.994 (row CAL3)
    assert "; v1.988, " not in status and "(row REC14a)" not in status  # from v1.993 (row DOC111)
    assert "; v1.987, " not in status and "(row REC14)" not in status  # from v1.992 (row DOC110)
    assert "; v1.986, " not in status and "(row TASK2)" not in status  # from v1.991 (row DOC109)
    assert "; v1.985, " not in status and "(row REG3)" not in status  # from v1.990 (row CAL1)
    assert "; v1.984, " not in status and "(row TASK1)" not in status  # from v1.989 (row DOC108)
    assert "; v1.983, " not in status and "(row JSON2)" not in status  # from v1.988 (row REC14a)
    assert "; v1.982, " not in status and "(row LOG8a)" not in status  # from v1.987 (row REC14)
    assert "; v1.981, " not in status and "(row LOG8)" not in status  # from v1.986 (row TASK2)
    assert "; v1.980, " not in status and "(row LOG7)" not in status  # from v1.985 (row REG3)
    assert "; v1.979, " not in status and "(row JSON1)" not in status  # from v1.984 (row TASK1)
    assert "; v1.978, " not in status and "(row LOG6s)" not in status  # from v1.983 (row JSON2)
    assert "; v1.977, " not in status and "(row LOG6q)" not in status  # from v1.982 (row LOG8a)
    assert "; v1.976, " not in status and "(row PRICE3)" not in status  # from v1.981 (row LOG8)
    assert "; v1.975, " not in status and "(row LOG6o)" not in status  # from v1.980 (row LOG7)
    assert "; v1.974, " not in status and "(row LOG6l)" not in status  # from v1.979 (row JSON1)
    assert "; v1.973, " not in status and "(row LOG6j)" not in status  # from v1.978 (row LOG6s)
    assert "; v1.972, " not in status and "(row LOG6e)" not in status  # from v1.977 (row LOG6q)
    assert "; v1.971, " not in status and "(row LOG6d)" not in status  # from v1.976 (row PRICE3)
    assert "; v1.970, " not in status and "(row LOG6b)" not in status  # from v1.975 (row LOG6o)
    assert "; v1.969, " not in status and "(row LOG6g)" not in status  # from v1.974 (row LOG6l)
    assert "; v1.968, " not in status and "(row LOG6c)" not in status  # from v1.973 (row LOG6j)
    assert "; v1.967, " not in status and "(row LOG6a)" not in status  # from v1.972 (row LOG6e)
    assert "; v1.966, " not in status and "(row LOG6)" not in status  # from v1.971 (row LOG6d)
    assert "; v1.965, " not in status and "(row LOG5i)" not in status  # from v1.970 (row LOG6b)
    assert "; v1.964, " not in status and "(row LOG5g)" not in status  # from v1.969 (row LOG6g)
    assert "; v1.963, " not in status and "(row LOG5e)" not in status  # from v1.968 (row LOG6c)
    assert "; v1.962, " not in status and "(row LOG5b)" not in status  # from v1.967 (row LOG6a)
    assert "; v1.961, " not in status and "(row LOG5a)" not in status  # from v1.966 (row LOG6)
    assert "; v1.960, " not in status and "(row LOG5)" not in status  # from v1.965 (row LOG5i)
    assert "; v1.959, " not in status and "(row LOG3c)" not in status  # from v1.964 (row LOG5g)
    assert "; v1.958, " not in status and "(row LOG2e)" not in status  # from v1.963 (row LOG5e)
    assert "; v1.957, " not in status and "(row LOG2d)" not in status  # from v1.962 (row LOG5b)
    assert "; v1.956, " not in status and "(row LOG2b)" not in status  # from v1.961 (row LOG5a)
    assert "; v1.955, " not in status and "(row LOG2c)" not in status  # from v1.960 (row LOG5)
    assert "; v1.954, " not in status and "(row LOG4)" not in status  # from v1.959 (row LOG3c)
    assert "; v1.953, " not in status and "(row LOG3b)" not in status  # from v1.958 (row LOG2e)
    assert "; v1.952, " not in status and "(row LOG2)" not in status  # from v1.957 (row LOG2d)
    assert "; v1.951, " not in status and "(row LOG3)" not in status  # from v1.956 (row LOG2b)
    assert "; v1.950, " not in status and "(row DOC103)" not in status  # from v1.955 (row LOG2c)
    assert "; v1.949, " not in status and "(row REC23)" not in status  # from v1.954 (row LOG4)
    assert "; v1.948, " not in status and "(row REC22)" not in status  # from v1.953 (row LOG3b)
    assert "; v1.947, " not in status and "(row REC21)" not in status  # from v1.952 (row LOG2)
    assert "; v1.946, " not in status and "(row REC20)" not in status  # from v1.951 (row LOG3)
    assert "; v1.945, " not in status and "(row REC19)" not in status  # from v1.950 (row DOC103)
    assert "; v1.944, " not in status and "(row REC18)" not in status  # from v1.949 (row REC23)
    assert "; v1.943, " not in status and "(row REC17)" not in status  # from v1.948 (row REC22)
    assert "; v1.942, " not in status and "(row REC12)" not in status  # from v1.947 (row REC21)
    assert "; v1.941, " not in status and "(row REC10)" not in status  # from v1.946 (row REC20)
    assert "; v1.940, " not in status and "(row REC7)" not in status  # from v1.945 (row REC19)
    assert "; v1.939, " not in status and "(row REC3)" not in status  # from v1.944 (row REC18)
    assert "; v1.938, " not in status and "(row REC2)" not in status  # from v1.943 (row REC17)
    assert "; v1.937, " not in status and "(row REC5)" not in status  # from v1.942 (row REC12)
    assert "; v1.936, " not in status and "(row REC6)" not in status  # from v1.941 (row REC10)
    assert "; v1.935, " not in status and "(row REC4)" not in status  # from v1.940 (row REC7)
    assert "; v1.934, " not in status and "(row REC1)" not in status  # from v1.939 (row REC3)
    assert "; v1.933, " not in status and "(row DOC100)" not in status  # from v1.938 (row REC2)
    assert "; v1.932, " not in status and "(row DOC102)" not in status  # from v1.937 (row REC5)
    assert "; v1.931, " not in status and "(row DOC101)" not in status  # from v1.936 (row REC6)
    assert "; v1.930, " not in status and "(row PRICE1f)" not in status  # from v1.935 (row REC4)
    assert "; v1.929, " not in status and "(row DOC98)" not in status  # from v1.934 (row REC1)
    assert "; v1.928, " not in status and "(row DOC99)" not in status  # from v1.933 (row DOC100)
    assert "; v1.927, " not in status and "(row DEL1ic2)" not in status  # from v1.932 (row DOC102)
    assert "; v1.926, " not in status and "(row DEL1ic1)" not in status  # from v1.931 (row DOC101)
    assert "; v1.925, " not in status and "(row DEL1ib)" not in status  # from v1.930 (row PRICE1f)
    assert "; v1.907, " not in status and "(row DOC84)" not in status  # from v1.912 (row ENSEMBLE1b)
    assert "; v1.906, " not in status and "(row VAL2)" not in status  # from v1.911 (row DOC90)
    assert "; v1.905, " not in status and "(row DEADLINE9)" not in status  # from v1.910 (row ENSEMBLE1a)
    assert "; v1.904, " not in status and "(row DEADLINE8)" not in status  # from v1.909 (row DOC89)
    assert "; v1.903, " not in status and "(row DOC49)" not in status  # from v1.908 (row DEADLINE10)
    assert "; v1.902, " not in status and "(row DOC83)" not in status  # from v1.907 (row DOC84)
    # v1.908's fifth and last, from v1.912 (row ENSEMBLE1b)
    assert status.endswith("(row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert "; v1.901, " not in status and "(row DEADLINE7)" not in status  # from v1.906 (row VAL2)
    assert "; v1.899, " not in status and "(row DEADLINE6)" not in status  # from v1.904 (row DEADLINE8)
    assert "; v1.900, " not in status and "(row DEADLINE6b)" not in status  # from v1.905 (row DEADLINE9)
    assert "; v1.898, " not in status and "(row DOC82)" not in status  # from v1.903 (row DOC49)
    assert "; v1.897, " not in status and "(row DOC81)" not in status  # from v1.902 (row DOC83)
    assert "; v1.896, " not in status and "(row DEADLINE5)" not in status  # from v1.901 (row DEADLINE7)
    assert "; v1.894, " not in status and "(row DEADLINE4)" not in status  # from v1.899 (row DEADLINE6)
    assert status.count("; v1.") == 4 and status.isascii() and "(row DEADLINE3)" not in status  # from v1.898
    assert status.endswith("having no trials (row STATSKEY1); earlier versions are in CHANGELOG.md)")  # from v1.912 (row ENSEMBLE1b)
