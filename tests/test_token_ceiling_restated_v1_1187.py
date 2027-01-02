"""DESIGN 7 v1.1187 (row COMPTOK2, with row PAIRTOK2, review iter-1185 should-fix 2 and iter-1186 should-fix 1):
v1.1185's and v1.1186's Not in this version items restated in place.

4.3 v1.1164's and v1.1166's Not in this version items each say the executor still records a provider completion of
`2**53 + 1` tokens (row COMPTOK1), which v1.1185 made false, and v1.1185's item named v1.1166's sentence alone; 7
v1.937's says a harness's side count too large for a float still raises `OverflowError` from `Model.cost` (row REC9),
which v1.1186 made false, and v1.1186's item named it not at all. From v1.1187 v1.1185's item names both 4.3
sentences as holding to v1.1184 alone, and v1.1186's names v1.937's as holding to v1.1185 alone. The stale sentences
keep their words, each its version's record. No function, message or output changes; the last two tests re-read what
made each sentence false.
"""

from pathlib import Path

import pytest

import test_executor_completion_ceiling_v1_1185 as v1185
import test_pair_side_ceiling_v1_1186 as v1186
from test_executor_completion_counts import bad, executor, one_model
from test_record_keys import MESSAGES

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
CEILING = 2 ** 53
STALE_4_3 = "the executor still records a provider completion of `2**53 + 1` tokens (row COMPTOK1)"
STALE_937 = "a harness's side count too large for a float still raises `OverflowError` from `Model.cost`"
CLAUSE = ("v1.1187, docs and tests: DESIGN 7 v1.1185's Not in this version item names 4.3 v1.1164's sentence that "
          "the executor records a provider completion of `2**53 + 1` tokens beside v1.1166's, and v1.1186's names "
          "v1.937's that a harness's side count too large for a float raises `OverflowError`, each holding to the "
          "version before the one that made it false (row COMPTOK2)")
LINE = ("- v1.1187 (2026-12-31): docs and tests (7, row COMPTOK2, with row PAIRTOK2, review iter-1185 should-fix 2 "
        "and iter-1186 should-fix 1). DESIGN 7 v1.1185's Not in this version item says 4.3 v1.1164's and v1.1166's "
        "sentences that the executor records a provider completion of `2**53 + 1` tokens hold to v1.1184 alone, and "
        "v1.1186's says v1.937's that a harness's side count too large for a float raises `OverflowError` holds to "
        "v1.1185 alone; no function, message or output changes.")


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _no_dash(text):
    return text.isascii() and "\u2013" not in text and "\u2014" not in text


def _block(start):
    lines = _lines()
    at = [i for i, x in enumerate(lines) if x.startswith(start)]
    assert len(at) == 1, start
    end = at[0] + 1
    while lines[end].startswith("  - "):
        end += 1
    return at[0], lines[at[0]:end]


def _not_in(start):
    at, block = _block(start)
    items = [x for x in block if x.startswith("  - Not in this version: ")]
    assert len(items) == 1, start
    return at, items[0]


# --- the spec -------------------------------------------------------------------------------------------------------

def test_the_two_4_3_sentences_stand_in_v1_1164s_and_v1_1166s_items_alone():
    lines = _lines()
    four3 = lines.index("### 4.3 Quality statistics (`stats.py`)")
    seven = lines.index("## 7. Execution with fallback (`executor.py`)")
    at1164, item1164 = _not_in("- v1.1164 a stats key's token totals within `2**53` per token trial ")
    at1166, item1166 = _not_in("- v1.1166 a monitor log's record and an outcome row within `2**53` ")
    assert four3 < at1164 < at1166 < seven
    assert item1164.count(STALE_4_3) == 1 and item1166.count(STALE_4_3) == 1
    assert sum(x.count(STALE_4_3) for x in lines) == 2  # the words kept, each its version's record


def test_v1_1185s_item_names_v1_1164s_sentence_beside_v1_1166s():
    _, item = _not_in("- v1.1185 a provider's counts within `2**53` ")
    words = ("4.3 v1.1164's and v1.1166's Not in this version sentences that the executor still records a provider "
             "completion of `2**53 + 1` tokens hold to v1.1184 alone (v1.1164's named from v1.1187, row COMPTOK2, "
             "review iter-1185 should-fix 2, where v1.1185 named v1.1166's alone)")
    assert item.count(words) == 1
    assert "4.3 v1.1166's Not in this version sentence that " not in item  # v1.1185's words until v1.1187
    assert item.count(", and v1.937's case of two counts a float holds ") == 1  # the sentence's next clause kept


def test_v1_937s_sentence_stands_in_its_item_and_v1_1186s_names_it():
    lines = _lines()
    seven = lines.index("## 7. Execution with fallback (`executor.py`)")
    at937, item937 = _not_in("- v1.937 a provider's counts ")
    at1186, item1186 = _not_in("- v1.1186 a pair harness's side counts within `2**53` ")
    assert seven < at1186 < at937
    assert item937.count(STALE_937 + ", both row REC9") == 1
    assert item1186.count(STALE_937 + " holds to v1.1185 alone") == 1
    assert sum(x.count(STALE_937) for x in lines) == 2  # v1.937's words kept, and v1.1186's naming of them


def test_v1_1186s_item_names_v1_937s_sentence_as_holding_to_v1_1185_alone():
    _, item = _not_in("- v1.1186 a pair harness's side counts within `2**53` ")
    words = ("From v1.1187 (row PAIRTOK2, review iter-1186 should-fix 1) this names v1.937's too: its Not in this "
             "version sentence that " + STALE_937 + " holds to v1.1185 alone, since from v1.1186 such a count is "
             "above the ceiling and is refused in this block's words before `Model.cost` is reached.")
    assert item.endswith(" " + words)
    assert item.count("that a harness's side counts take no ceiling hold to v1.1185 alone. ") == 1  # v1.1186's kept
    assert _no_dash(item) and len(item.encode("utf-8")) <= 6000


# --- what made each sentence false ----------------------------------------------------------------------------------

def test_a_completion_of_2_53_plus_1_is_refused_with_no_record():
    ex, monitor, _ = executor(one_model(), {"x/small": bad("output_tokens", CEILING + 1)})
    with pytest.raises(ValueError) as caught:
        ex.call("t", MESSAGES)
    assert str(caught.value) == v1185.over("x/small", "output_tokens", CEILING + 1)
    assert monitor.records == []


@pytest.mark.parametrize("key", v1186.KEYS)
def test_a_side_count_no_float_holds_is_refused_before_model_cost(key):
    message, records = v1186.refused(v1186.giving(**{key: 10 ** 309, v1186.KIND[key]: 0}))
    assert message == v1186.over(v1186.FIRST, key, 10 ** 309) and records == []


def test_the_changelog_holds_v1_1187_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1187_and_the_status_line_leads_with_it until v1.1188 (row PAIRTOK4),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1187_and_its_clause_comes_second_in_the_status_line until v1.1191 (row IDX2),
    # whose clause made v1.1187's the line's last, and
    # test_the_changelog_holds_v1_1187_and_its_clause_ends_the_status_line until v1.1192 (row IDX3),
    # whose clause pushed v1.1187's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-18] == LINE
    assert line[-19].startswith("- v1.1186 (2026-12-31): ")
    assert line[-17].startswith("- v1.1188 (2027-01-01): ")  # from v1.1188 (row PAIRTOK4)
    assert line[-16].startswith("- v1.1189 (2027-01-01): ")  # from v1.1189 (row PROV1)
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
    assert sum(x.startswith("- v1.1187 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row PAIRTOK4); v1.1187, " not in status and CLAUSE not in status  # from v1.1192 (row IDX3), whose clause pushed v1.1187's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row SHOWN12)" not in status and "; v1.1182, " not in status  # from v1.1204 (row CL1)
    assert "; v1.1183, " not in status and "(row SHOWN13)" not in status  # from v1.1188 (row PAIRTOK4)
    assert "; v1.1184, " not in status and "(row RW3)" not in status  # from v1.1189 (row PROV1)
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
