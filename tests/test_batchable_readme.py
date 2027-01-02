"""DESIGN 5.2 v1.771 (row BATCH1g, the last part of BATCH1): README's paragraph on a batchable task.

`## Running it in production` gains one paragraph of 632 bytes, right after the one on keeping a model to its tasks
and before the one on a prompt cache: a task whose work can wait may set `"batchable": true` (4.2 v1.767); under
`cost_effective` `select` and `select_pair` then price each model they weigh at its row's batch rates, else at its
standard ones, each candidate's `price_kind` naming which (5.2 v1.767 and v1.768); submitting the batch stays the
caller's, as the executor calls each model at once and records and budgets each attempt at standard rates (4.2
v1.767, 5.2 v1.769); and the bundled file gives batch rates on three Anthropic rows only, so until other rows carry
them the ranking across vendors is one-sided (9 v1.770's stated limit). Each claim is checked against the clause that
states it and on the bundled registry by hand. The paragraph and its blank line are the fifteenth `LATER` entry, so
the section less `LATER` keeps its 18,426 bytes, and the README less them is v1.770's byte for byte.
"""

import hashlib
import json
import re
from pathlib import Path

import pytest

from model_routing import (Completion, DATA_DIR, Executor, FakeProvider, Monitor, Registry, Router, Stats, Task,
                           load_tasks)
from test_readme_production import PRODUCTION, PRODUCTION_CAP, PRODUCTION_CAP_V1_629, cap_problems, link_problems, paragraphs, size
from test_readme_trim import GROWN_V1_898, GROWN_V1_902, GROWN_V1_907, GROWN_V1_909, GROWN_V1_927, GROWN_V1_928, GROWN_V1_953, GROWN_V1_956, GROWN_V1_1010, GROWN_V1_1023, GROWN_V1_1032, GROWN_V1_1035, ADDED_V1_980, ADDED_V1_919, GROWN_V1_922  # v1.898 (row DOC82)
from test_readme_trim import ADDED_V1_850  # v1.850 (row DOC70)
from test_readme_trim import (ADDED_V1_762, ADDED_V1_771, CUT_V1_773, ADDED_V1_774, ADDED_V1_776, ADDED_V1_781, ADDED_V1_782, ADDED_V1_783, ADDED_V1_804, ADDED_V1_807, BATCH_LEAD, CACHE_LEAD, LATER, README_SHA256_V1_764,
                              README_SHA256_V1_770, SCOPE_LEAD, without_later, without_v1_765, without_v1_771,
                              without_v1_773, without_v1_779)
from test_readme_trim import GROWN_V1_820  # v1.820 (row DOC67)
from test_readme_trim import ADDED_V1_824  # v1.824 (row E28b)
from test_readme_trim import GROWN_V1_832  # v1.832 (row E28d)
from test_readme_trim import GROWN_V1_851  # v1.851 (row T115)
from test_readme_trim import GROWN_V1_852  # v1.852 (row T116)
from test_readme_trim import GROWN_V1_869  # v1.869 (row DOC72)
from test_readme_trim import ADDED_V1_870  # v1.870 (row DOC73)
from test_readme_trim import ADDED_V1_872  # v1.872 (row DOC76)
from test_readme_trim import ADDED_V1_875, GROWN_V1_875  # v1.875 (row BUDGET7b)
from test_readme_trim import ADDED_V1_885  # v1.885 (row DOC77)
from test_readme_trim import GROWN_V1_886  # v1.886 (row DOC78)
from test_readme_trim import GROWN_V1_887  # v1.887 (row T130)
from test_readme_trim import GROWN_V1_888  # v1.888 (row T131)
from test_readme_trim import ADDED_V1_889  # v1.889 (row DOC79)
from test_readme_trim import ADDED_V1_897  # v1.897 (row DOC81)
from test_readme_trim import ADDED_V1_1077  # v1.1077 (row TAG2): the tag:delegated sentence

ROOT = Path(__file__).resolve().parents[1]
PARAGRAPH = ("A task whose work can wait may set `\"batchable\": true`: under `cost_effective`, `select` and "
             "`select_pair` then price each model they weigh at the batch rates its `models.json` row gives, else at "
             "its standard ones, each candidate's `price_kind` naming which, while submitting the batch stays yours, "
             "as the executor calls each model at once and records and budgets each attempt at standard rates; the "
             "bundled file gives batch rates on five Anthropic rows and grok-4.7, so until OpenAI rows carry them a "
             "batchable task weighs those six at batch rates, the ten others at standard, one-sided across vendors "
             "(`DESIGN.md` 4.2, 5.2 and 9).")  # v1.780 (row BATCH1j), v1.781 (row P3f), v1.782 (row P3g) and v1.783
# (row P3h) restated it in its bytes
SECTION_V1_770, WITHOUT_LATER_V1_770 = 26_969, 18_426
BATCH_ROWS = ["anthropic/claude-fable-5.1", "anthropic/claude-fable-5.2", "anthropic/claude-haiku-5.5",
              "anthropic/claude-opus-5.5", "anthropic/claude-sonnet-5.5",
              "xai/grok-4.7"]  # Haiku 5.5 from v1.779 (row BATCH1h), grok from v1.780, Fable 5.2 from v1.781 (row P3f)


def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


def _section(design, head, nxt):
    return design[design.index(head):design.index(nxt)]


def _bullet(design, head, nxt, opening):
    [line] = [x for x in _section(design, head, nxt).splitlines() if x.startswith(opening)]
    return line


# --- the paragraph ----------------------------------------------------------------------------------------------------

def test_the_paragraph_is_one_sentence_once_between_the_scope_and_cache_paragraphs():
    text = read("README.md")
    found = paragraphs(text, PRODUCTION)
    assert text.count(PARAGRAPH) == 1 and found.count(PARAGRAPH) == 1 and PARAGRAPH.startswith(BATCH_LEAD)
    at = found.index(PARAGRAPH)
    assert found[at - 1].startswith(SCOPE_LEAD) and found[at + 1].startswith(CACHE_LEAD)
    assert len(PARAGRAPH.encode("utf-8")) == 632 and ADDED_V1_771 == 634
    assert PARAGRAPH.isascii() and "\u2014" not in PARAGRAPH and "\u2013" not in PARAGRAPH and "v1." not in PARAGRAPH
    assert ". " not in PARAGRAPH and PARAGRAPH.endswith(" (`DESIGN.md` 4.2, 5.2 and 9).")  # one sentence, one pointer
    assert "](" not in PARAGRAPH and link_problems(PARAGRAPH) == []  # it names no lesson
    for name in ('`"batchable": true`', "`cost_effective`", "`select`", "`select_pair`", "`models.json`",
                 "`price_kind`"):
        assert PARAGRAPH.count(name) == 1, name
    assert "anthropic/" not in PARAGRAPH and not re.search(r"\brows? [A-Z]+\d", PARAGRAPH)  # no model ID, no row (5.2 v1.771)
    # from v1.804 (row BUDGET2d2) the paragraph on rate limits is the sixteenth entry, right after it
    assert LATER[-2] == (BATCH_LEAD, ADDED_V1_771) and len(LATER) == 16


def test_the_section_takes_it_under_its_cap_and_the_readme_less_it_is_v1_770s():
    text = read("README.md")
    v1_770 = without_v1_771(text)
    # from v1.773 (row P2c3) on v1.772's bytes, which without_v1_773 puts back first
    # from v1.779 (row BATCH1h) the paragraph in v1.772's bytes is v1.778's, which without_v1_779 gives
    assert v1_770 == without_v1_773(text).replace(without_v1_779(PARAGRAPH) + "\n\n", "", 1) != text
    assert hashlib.sha256(v1_770.encode("utf-8")).hexdigest() == README_SHA256_V1_770
    assert hashlib.sha256(without_v1_765(text).encode("utf-8")).hexdigest() == README_SHA256_V1_764
    assert size(v1_770, PRODUCTION) == SECTION_V1_770 == 26_724 + ADDED_V1_762
    # 27,603 bytes and 2,397 to spare until v1.804 (row BUDGET2d2) adds the paragraph on rate limits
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
    assert size(text, PRODUCTION) - GROWN_V1_820 - ADDED_V1_850 - GROWN_V1_851 - GROWN_V1_852 - GROWN_V1_869 - ADDED_V1_870 - ADDED_V1_872 - ADDED_V1_875 - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 == SECTION_V1_770 + ADDED_V1_771 + ADDED_V1_804 == 28_809 <= PRODUCTION_CAP_V1_629 == 30_000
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
    assert PRODUCTION_CAP_V1_629 - size(text, PRODUCTION) + GROWN_V1_820 + ADDED_V1_850 + GROWN_V1_851 + GROWN_V1_852 + GROWN_V1_869 + ADDED_V1_870 + ADDED_V1_872 + ADDED_V1_875 + ADDED_V1_885 + GROWN_V1_886 + GROWN_V1_887 + GROWN_V1_888 + GROWN_V1_898 + GROWN_V1_902 + GROWN_V1_907 + GROWN_V1_909 + GROWN_V1_927 + GROWN_V1_928 + GROWN_V1_953 + GROWN_V1_956 + GROWN_V1_1010 + GROWN_V1_1023 + GROWN_V1_1032 + GROWN_V1_1035 == 1_191 and cap_problems(text, PRODUCTION_CAP, PRODUCTION) == []
    assert size(without_later(text), PRODUCTION) == WITHOUT_LATER_V1_770  # the section less LATER keeps its bytes
    # the transcripts keep their bytes: the paragraph is the README's only change, and it holds no ```text block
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
    assert "```" not in PARAGRAPH and len(text.encode("utf-8")) - len(v1_770.encode("utf-8")) == ADDED_V1_771 - CUT_V1_773 + ADDED_V1_774 + ADDED_V1_776 + ADDED_V1_781 + ADDED_V1_782 + ADDED_V1_783 + ADDED_V1_804 + GROWN_V1_820 + ADDED_V1_850 + GROWN_V1_851 + GROWN_V1_852 + GROWN_V1_869 + ADDED_V1_870 + ADDED_V1_872 + GROWN_V1_875 + ADDED_V1_885 + GROWN_V1_886 + GROWN_V1_887 + GROWN_V1_888 + GROWN_V1_898 + GROWN_V1_902 + GROWN_V1_907 + GROWN_V1_909 + GROWN_V1_927 + GROWN_V1_928 + GROWN_V1_953 + GROWN_V1_956 + GROWN_V1_1010 + GROWN_V1_1023 + GROWN_V1_1032 + GROWN_V1_1035 + ADDED_V1_1077 + ADDED_V1_980 + ADDED_V1_919 + GROWN_V1_922 + ADDED_V1_889 + ADDED_V1_897 + ADDED_V1_807 + ADDED_V1_824 + GROWN_V1_832  # v1.773 (row P2c3) less its cut


# --- each claim against the clause that states it -------------------------------------------------------------------

CLAIMS = [
    ('may set `"batchable": true`', "### 4.2 Task", "### 4.3 ", "- v1.767 batchable work (row BATCH1b, ",
     ["`batchable: bool = False`, True when the task's work need not be answered at once",
      "`load_tasks` reads it from a JSON `true` or `false`, and a row without it gets `False`"]),
    ("under `cost_effective`, `select` and `select_pair` then price each model they weigh at the batch rates its "
     "`models.json` row gives, else at its standard ones", "### 5.2 ", "### 5.3 ",
     "- v1.767 batch rates in `select` (row BATCH1b, ",
     ["under `cost_effective`, on a task whose `batchable` is True (4.2 v1.767)",
      "a model with batch rates at them on every token", "and one without at its standard rates"]),
    ("`select` and `select_pair`", "### 5.2 ", "### 5.3 ",
     "- v1.768 batch rates on a cascade, a procedure and a pair (row BATCH1d, ",
     ["and `select_pair`'s root and leaf", "at its own batch rates when it has them and its standard rates when not"]),
    ("each candidate's `price_kind` naming which", "### 5.2 ", "### 5.3 ",
     "- v1.767 batch rates in `select` (row BATCH1b, ", ['its `price_kind` `"batch"` or `"standard"` (5.1 v1.767)']),
    ("while submitting the batch stays yours", "### 4.2 Task", "### 4.3 ", "- v1.767 batchable work (row BATCH1b, ",
     ["The library sends no call to a batch endpoint: submitting a batch and collecting its answers stay the "
      "caller's"]),
    ("as the executor calls each model at once and records and budgets each attempt at standard rates", "### 5.2 ",
     "### 5.3 ", "- v1.769 standard rates on the other paths (row BATCH1e, ",
     ["The executor (7) sends each attempt to the provider at once, never to a batch endpoint (4.2 v1.767), so it "
      "records, holds and budgets each attempt at the standard rates that call pays"]),
    # from v1.780 (row BATCH1j) the two claims below were 9 v1.780's, and from v1.781 (row P3f) they are 9 v1.781's,
    # each time restated in their bytes (SWAPS_V1_780, SWAPS_V1_781); from v1.782 (row P3g) the second is 9 v1.782's
    # (SWAPS_V1_782), and from v1.783 (row P3h) 9 v1.783's (SWAPS_V1_783)
    ("the bundled file gives batch rates on five Anthropic rows and grok-4.7", "## 9. Data files", "## 10. CLI",
     "- v1.781 the `anthropic/claude-fable-5.2` row (row P3f, ",
     ["`batch_price_in` 4, `batch_price_out` 20", "`anthropic/claude-fable-5.1` stays"]),
    ("so until OpenAI rows carry them a batchable task weighs those six at batch rates, the ten others at standard, "
     "one-sided across vendors", "## 9. Data files", "## 10. CLI",
     "- v1.783 the `openai/gpt-6.2-astra` and `openai/gpt-6.1-terra` rows (row P3h, ",
     ["a batchable task's five Anthropic rows and `xai/grok-4.7` are weighed at batch rates against the ten OpenAI "
      "rows at standard rates", "so across vendors the comparison stays one-sided", "no batch rate, since neither "
      "page says how batch meets the 272K tier"]),
    ("(`DESIGN.md` 4.2, 5.2 and 9)", "### 5.2 ", "### 5.3 ", "- v1.771 README batchable task (row BATCH1g, ",
     ["and its one pointer to this file (4.2, 5.2 and 9)"]),
]


@pytest.mark.parametrize("words, head, nxt, opening, stated", CLAIMS, ids=[c[0][:40] for c in CLAIMS])
def test_each_claim_is_the_clause_that_states_it(words, head, nxt, opening, stated):
    assert PARAGRAPH.count(words) == 1, words
    line = _bullet(read("DESIGN.md"), head, nxt, opening)
    for phrase in stated:
        assert line.count(phrase) == 1, phrase


# --- the claims on the bundled registry, by hand --------------------------------------------------------------------

def _bundled():
    return Registry.load(DATA_DIR / "models.json")


def test_a_tasks_file_row_with_batchable_true_loads_as_batchable(tmp_path):
    path = tmp_path / "tasks.json"
    path.write_text(json.dumps({"tasks": [{"name": "t", "bar": 0.8, "batchable": True}]}), encoding="utf-8")
    assert load_tasks(path)["t"].batchable is True


def test_select_prices_the_five_rows_at_batch_rates_and_every_other_at_standard():
    registry = _bundled()
    stats = Stats()
    for model in registry.models:
        stats.add("t", model.id, 98, 100)  # every row clears the 0.8 bar, so each candidate is priced
    for_batch = Router(registry, {"t": Task("t", 0.8, batchable=True)}, stats).select("t", "cost_effective")
    plain = Router(registry, {"t": Task("t", 0.8)}, stats).select("t", "cost_effective")
    by_id = {c.model_id: c for c in for_batch.candidates}
    assert sorted(i for i, c in by_id.items() if c.price_kind == "batch") == BATCH_ROWS
    assert all(c.price_kind == "standard" for i, c in by_id.items() if i not in BATCH_ROWS)
    assert len(by_id) == len(registry.models) == 16  # 13 from v1.781 (row P3f), 14 from v1.782 (row P3g), 16 from
    # v1.783 (row P3h)
    for model in registry.models:  # the task's default 1,000 input and 200 output tokens
        batch = model.id in BATCH_ROWS
        assert by_id[model.id].list_cost == pytest.approx(model.cost(1000, 200, batch=batch), rel=1e-12), model.id
    # the one-sided limit by hand: Sonnet 5.5 and GPT-6 Sol are both 2 and 10 standard, only Sonnet's row has 1 and 5
    assert by_id["anthropic/claude-sonnet-5.5"].list_cost == pytest.approx(0.002, rel=1e-12)
    assert by_id["openai/gpt-6-sol"].list_cost == pytest.approx(0.004, rel=1e-12)
    assert all(c.price_kind is None for c in plain.candidates)


def test_select_pair_prices_a_side_with_batch_rates_at_them():
    registry = _bundled()
    stats = Stats()
    stats.add("t", "anthropic/claude-sonnet-5.5+openai/gpt-6-sol", 99, 100)
    router = Router(registry, {"t": Task("t", 0.8, batchable=True)}, stats)
    [pair] = router.select_pair("t", ["anthropic/claude-sonnet-5.5"], ["openai/gpt-6-sol"], "cost_effective").candidates
    # each side at the task's 1,000 and 200 tokens: Sonnet 5.5 at 1 and 5, GPT-6 Sol at its standard 2 and 10
    assert pair.price_kind == "batch"
    assert pair.list_cost == pytest.approx((1000 * 1 + 200 * 5 + 1000 * 2 + 200 * 10) / 1_000_000, rel=1e-12)


def test_the_executor_routes_and_records_a_batchable_call_at_standard_rates():
    # named test_the_executor_routes_at_batch_rates_and_records_the_call_at_standard_ones until v1.785 (row
    # BATCH1f): from 7 v1.785 the executor routes a batchable task at the standard rates its call pays, so the two
    # rows tie at 0.004 and GPT-6 Sol's higher bound wins, where select alone still routes Sonnet 5.5 at its batch
    # 0.002; with GPT-6 Sol excluded Sonnet 5.5 is called at once at its standard 0.004, as the paragraph says
    bundled = _bundled()
    registry = Registry([bundled.get("anthropic/claude-sonnet-5.5"), bundled.get("openai/gpt-6-sol")])
    stats = Stats()
    stats.add("t", "anthropic/claude-sonnet-5.5", 95, 100)
    stats.add("t", "openai/gpt-6-sol", 98, 100)
    router = Router(registry, {"t": Task("t", 0.8, batchable=True)}, stats)
    reply = lambda messages: Completion("ok", 1000, 200)  # noqa: E731
    standard = (1000 * 2 + 200 * 10) / 1_000_000
    assert router.select("t").primary == "anthropic/claude-sonnet-5.5"
    for excluded, model in (((), "openai/gpt-6-sol"), (("openai/gpt-6-sol",), "anthropic/claude-sonnet-5.5")):
        monitor = Monitor()
        executor = Executor(router, FakeProvider({"anthropic/claude-sonnet-5.5": reply, "openai/gpt-6-sol": reply}),
                            monitor=monitor, now=lambda: "2026-01-02T03:04:05Z", id_factory=lambda: "c1")
        result = executor.call("t", [{"role": "user", "content": "x"}], exclude_models=excluded)
        assert result.decision.primary == result.model == model
        assert [a.cost_usd for a in result.attempts] == [pytest.approx(standard, rel=1e-12)]
        assert [r["cost_usd"] for r in monitor.records] == [pytest.approx(standard, rel=1e-12)]


# --- the spec and the changelog -------------------------------------------------------------------------------------

def test_design_5_2_states_v1_771_after_v1_762s_readme_bullet_and_the_changelog_once():
    design = read("DESIGN.md")
    two = _section(design, "\n### 5.2 ", "\n### 5.3 ")
    lines = two.splitlines()
    mine = _bullet(design, "\n### 5.2 ", "\n### 5.3 ", "- v1.771 README batchable task (row BATCH1g, ")
    assert lines[lines.index(mine) - 1].startswith("- v1.762 README depth cap (row DEL3a; ")
    for kept in ("gains one paragraph of 632 bytes",
                 "right after the one on keeping a model to its tasks (`scope_tasks`) and before the one on a prompt "
                 "cache", "9 v1.770's stated limit", "It names no lesson, row, model ID or rate.",
                 "This amends 9 v1.770's sentence that README's sentence on a batchable task is row BATCH1g: it is "
                 "this paragraph.", "The paragraph and its blank line, 634 bytes, are the fifteenth entry",
                 "so the section is 27,603 bytes by the 12.8 measure, 2,397 under v1.629's 30,000-byte cap",
                 "the section less `LATER` stays 18,426", "the README less them is v1.770's, byte for byte",
                 "`.call` routing to the model cheaper at batch rates while its call pays standard ones (v1.769, row "
                 "BATCH1f)", "`price_kind` in `select --json` but not in its table (v1.767, row BATCH1i)",
                 "No evidence file or README transcript changes."):
        assert mine.count(kept) == 1, kept
    assert mine.isascii() and len(mine.encode("utf-8")) <= 6_000
    changelog = read("CHANGELOG.md").rstrip("\n").splitlines()
    assert changelog[-432].startswith("- v1.771 (2026-12-02): spec, docs and tests (5.2, row BATCH1g, the last part of "
                                    "BATCH1). README's production section gains one paragraph, ")
    assert changelog[-432].endswith(" Every README transcript and evidence file keeps its bytes.")
    assert changelog[-432].isascii() and len(changelog[-432].encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.771 ") for line in changelog) == 1
    status = design.splitlines()[2]
    # from v1.772 (row P2c2) its clause was second, right after v1.772's, and from v1.775 (row P2d) it ended the line,
    # v1.770's having left it; from v1.776 (row PRICE2b) it is in CHANGELOG.md alone, so v1.772's ended the line
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")
    assert "; v1.771, " not in status and "(row BATCH1g)" not in status
    assert status.endswith("(row PROMCOMB1); earlier versions are in CHANGELOG.md)")
    assert status.isascii()
