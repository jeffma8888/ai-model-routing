"""DESIGN 5.2 v1.875 (row BUDGET7b, the last part of row BUDGET7): README names a limiter of your own over a store
the processes share.

From v1.873 (4.6, row BUDGET7a) an executor takes any limiter whose `reserve`, `reserve_all` and `close` are callable
and keep the contract 4.6 v1.873 states, so processes that share one API key can count in one store. README still
said a limit shared by many processes needs a gateway or the provider's own. From v1.875 the paragraph on rate limits
in `## Running it in production` names, beside those two, a limiter of your own over a store the processes share,
by its three methods, its pointer to 4.6 kept; and the Limitations line, which keeps that budgets hold inside one
process, names that limiter for requests and tokens per window alone, since a limiter counts those and not spend,
which a budget's ledger counts in one process (4.6). 4.6 v1.873's README pointer, its clause on what `.call_workflow`
reads of a refusal and its sentence on what the executor passes by place are restated in place (review iter-786 nits
1 and 2). The words' 127 bytes come out of the room the one DESIGN 5.2 room sentence states, restated in place:
29,163 of the section's 30,000-byte cap, 837 bytes of room. The README less v1.875's words is v1.874's byte for byte
(without_v1_875), which are v1.872's, and every README transcript keeps its bytes. A docs slice: no package module
changes.
"""

import ast
import hashlib
import inspect
import re
from pathlib import Path

from model_routing import executor as executor_module
from test_readme_production import PRODUCTION, PRODUCTION_CAP, PRODUCTION_CAP_V1_629, paragraphs, section_lines, size
from test_readme_trim import GROWN_V1_898, GROWN_V1_902, GROWN_V1_907, GROWN_V1_909, GROWN_V1_927, GROWN_V1_928, GROWN_V1_953, GROWN_V1_956, GROWN_V1_1010, GROWN_V1_1023, GROWN_V1_1032, GROWN_V1_1035  # v1.898 (row DOC82)
from test_readme_trim import (ADDED_V1_875, HEALTH_LEAD, LIMITS_V1_874, LIMITS_V1_875, RATE_LEAD, README_SHA256_V1_871,
                              README_SHA256_V1_874, REPLAYS_V1_870, SHARED_V1_874, SHARED_V1_875, SWAPS_V1_875,
                              without_v1_872, without_v1_875)
from test_readme_trim import ADDED_V1_885  # v1.885 (row DOC77)
from test_readme_trim import GROWN_V1_886  # v1.886 (row DOC78)
from test_readme_trim import GROWN_V1_887  # v1.887 (row T130)
from test_readme_trim import GROWN_V1_888  # v1.888 (row T131)

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
SECTION_V1_874, SECTION_V1_875, ROOM_V1_875 = 29_036, 29_163, 837
POINTER = "(`DESIGN.md` 4.6, 6, 7, 8.1, 8.3 and 10)"
METHODS = ("reserve", "reserve_all", "close")
LIMITS_LEAD = "- Budgets hold inside one process, and a `warn` budget writes a log record, "
TRANSCRIPT = re.compile(r"```text\n.*?```", re.S)


def _readme():
    return README.read_text(encoding="utf-8")


def _rate(text):
    [found] = [p for p in paragraphs(text, PRODUCTION) if p.startswith(RATE_LEAD)]
    return found


def _limits(text):
    return "".join(section_lines(text, "## Limitations and non-goals (v1)"))


def _four6():
    design = DESIGN.read_text(encoding="utf-8")
    return design[design.index("### 4.6 Budgets"):design.index("### 4.7 Promotion checks")].rstrip("\n").split("\n")


def _five2():
    design = DESIGN.read_text(encoding="utf-8")
    return design.split("\n### 5.2 ", 1)[1].split("\n### 5.3 ", 1)[0].split("\n")


def test_the_rate_paragraph_names_a_limiter_of_your_own_by_its_three_methods():
    rate = _rate(_readme())
    assert SWAPS_V1_875 == ((SHARED_V1_874, SHARED_V1_875), (LIMITS_V1_874, LIMITS_V1_875))
    assert rate.count(SHARED_V1_875) == 1 and SHARED_V1_874 not in rate and "still needs a gateway" not in rate
    assert SHARED_V1_875 == ("A limit shared by many processes needs a gateway, the provider's own, or a limiter of "
                             "your own over a store they share: any object whose `reserve`, `reserve_all` and `close` "
                             "keep `RateLimiter`'s contract " + POINTER + ".")
    # the sentence keeps its place: after the pair sentence, before Grab's quote and the replays
    assert rate.index("must call it before each side call. ") < rate.index(SHARED_V1_875)
    assert rate.index(SHARED_V1_875) < rate.index("Grab found that ") < rate.index(REPLAYS_V1_870)
    assert rate.count(POINTER) == 1 and "v1." not in rate and "BUDGET7" not in rate
    assert SHARED_V1_875.isascii() and "\u2013" not in SHARED_V1_875 and "\u2014" not in SHARED_V1_875


def test_the_three_methods_it_names_are_the_ones_the_executor_checks_and_calls():
    # what README names is the executor's check (7 v1.873) and every limiter call it makes (4.6 v1.873)
    assert executor_module._LIMITER_METHODS == METHODS
    tree = ast.parse(inspect.getsource(executor_module))
    called = set()
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and isinstance(node.func.value, ast.Attribute) and node.func.value.attr == "rate_limiter"):
            called.add(node.func.attr)
    assert called == set(METHODS)
    rate = _rate(_readme())
    assert all(rate.count(f"`{name}`") == 1 for name in METHODS)


def test_the_executor_passes_batch_by_keyword_and_every_other_argument_by_place():
    # review iter-786 nit 2: what 4.6 v1.873's restated sentence says, read from the source's calls
    tree = ast.parse(inspect.getsource(executor_module))
    calls = [node for node in ast.walk(tree)
             if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
             and isinstance(node.func.value, ast.Attribute) and node.func.value.attr == "rate_limiter"]
    shapes = sorted((call.func.attr, len(call.args), tuple(k.arg for k in call.keywords)) for call in calls)
    assert shapes == [("close", 2, ()), ("reserve", 2, ("batch",)), ("reserve", 2, ("batch",)),
                      ("reserve_all", 1, ("batch",))]


def test_the_limitations_line_names_the_limiter_and_keeps_budgets_in_one_process():
    limits = _limits(_readme())
    assert limits.count(LIMITS_LEAD + LIMITS_V1_875 + " No async execution or streaming. ") == 1
    assert LIMITS_V1_874 not in limits and limits.count("a limiter of your own") == 1
    # for requests and tokens per window alone: a budget's spend is the ledger's, which counts in one process
    assert LIMITS_V1_875.count("or for requests and tokens per window a limiter of your own over a store they share") == 1
    assert LIMITS_V1_875.startswith(LIMITS_V1_874[:-len(" ([Running it in production](#running-it-in-production)).")])
    assert LIMITS_V1_875.isascii()


def test_the_section_holds_the_stated_room():
    text = _readme()
    assert ADDED_V1_875 == len(SHARED_V1_875.encode("utf-8")) - len(SHARED_V1_874.encode("utf-8")) == 127
    assert size(without_v1_875(text), PRODUCTION) == SECTION_V1_874
    # from v1.885 (row DOC77) the section holds its 516 bytes on the outage replay too
    # (tests/test_readme_outage_replay_v1_885.py)
    assert size(text, PRODUCTION) - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 == SECTION_V1_874 + ADDED_V1_875 == SECTION_V1_875 <= PRODUCTION_CAP_V1_629
    assert PRODUCTION_CAP_V1_629 - SECTION_V1_875 == ROOM_V1_875
    found = paragraphs(text, PRODUCTION)
    assert len(found) == len(paragraphs(without_v1_875(text), PRODUCTION))
    [at] = [i for i, p in enumerate(found) if p.startswith(RATE_LEAD)]
    assert found[at + 1].startswith(HEALTH_LEAD)


def test_the_readme_less_v1_875_has_v1_874s_bytes_and_every_transcript_its_own():
    text = _readme()
    assert hashlib.sha256(without_v1_875(text).encode("utf-8")).hexdigest() == README_SHA256_V1_874
    assert TRANSCRIPT.findall(text) == TRANSCRIPT.findall(without_v1_875(text)) != []
    # without_v1_872 reads through without_v1_875, so it still gives v1.871's bytes
    assert hashlib.sha256(without_v1_872(text).encode("utf-8")).hexdigest() == README_SHA256_V1_871


def test_without_v1_875_returns_a_text_without_the_words_as_it_is():
    text = _readme()
    assert without_v1_875(without_v1_875(text)) == without_v1_875(text) != text
    assert without_v1_875("no such words") == "no such words"


def test_design_4_6_v1_873_restates_its_readme_pointer_and_takes_review_iter_786_nits_1_and_2():
    b46 = _four6()[-21]  # from v1.1195 (row RL1), whose block of ten lines follows it, and v1.1199 (row RL2), whose
    # block of ten lines follows that and ends 4.6
    assert b46.startswith("  - v1.873 a limiter of the caller's own (row BUDGET7, part BUDGET7a; 7 v1.873): ")
    assert "README's Limitations line is row BUDGET7b's." not in b46
    assert b46.endswith("README's paragraph on rate limits and its Limitations line name a limiter of the caller's "
                        "own from v1.875 (5.2, row BUDGET7b).")
    # nit 1: `.call_workflow` reads `.decision` of any refusal and `.attempts` only of the step's own
    assert b46.count("and in `.call_workflow` `.decision` of any that reaches it and `.attempts` of a step's own, the "
                     "one whose `.decision` is the step's, the constructor's None and `()` until a call sets them (7 "
                     "v1.798; restated at v1.875, review iter-786 nit 1);") == 1
    assert "`.decision` and `.attempts` of any that reaches `.call_workflow`" not in b46
    source = inspect.getsource(executor_module.Executor.call_workflow)
    assert source.index("if exc.decision is not routed:") < source.index("for attempt in exc.attempts)", source.index(
        "except RateLimited as exc:"))
    # nit 2: every argument but `batch` by place
    assert b46.count("`batch` is always passed by keyword and every other argument by place, `model`, `tokens`, "
                     "`reservations` and `seconds` (restated at v1.875, row BUDGET7b, review iter-786 nit 2).") == 1
    assert "`seconds` passed by place" not in b46 and "always passed by keyword." not in b46
    assert len(b46.encode("utf-8")) <= 6_000 and b46.isascii()


def test_design_5_2_states_v1_875_after_v1_872_and_restates_the_room():
    lines = _five2()
    [mine] = [line for line in lines if line.startswith("- v1.875 ")]
    at = lines.index(mine)
    assert lines[at - 1].startswith("- v1.872 README 503 close (row DOC76, ")
    assert lines[at + 1].startswith("- v1.885 README outage replay (row DOC77; ")  # from v1.885
    assert lines[at + 2].startswith("- v1.886 README whole-call deadline (row DOC78, ")  # from v1.886
    assert lines[at + 3].startswith("- v1.887 README deadline record under a monitor (row T130, ")  # from v1.887
    assert lines[at + 4].startswith("- v1.888 README deadline runs on (row T131, ")  # from v1.888
    assert lines[at + 5].startswith("- v1.895 README deadline count (row DOC80; ")  # from v1.895
    assert lines[at + 6].startswith("- v1.897 README workflow deadline (row DOC81; ")  # from v1.897
    assert lines[at + 7].startswith("- v1.898 README hand-off deadline (row DOC82; ")  # from v1.898
    assert lines[at + 8].startswith("- v1.902 README pair deadline (row DOC83; ")  # from v1.902
    assert lines[at + 9].startswith("- v1.907 README later-call deadline (row DOC84; ")  # from v1.907
    assert lines[at + 10].startswith("- v1.909 README procedure time left (row DOC89; ")  # from v1.909
    assert lines[at + 11].startswith("- v1.927 README pair side sums (row DEL1ic, part DEL1ic2; ")  # from v1.927
    assert lines[at + 12].startswith("- v1.928 README current prices argument (row DOC99, ")  # from v1.928
    assert lines[at + 14].startswith("- v1.953 README log write errors (row LOG3b; ")  # from v1.953 (row LOG3b)
    assert lines[at + 15].startswith("- v1.956 README live log reader (row LOG2b, ")  # from v1.956 (row LOG2b)
    assert lines[at + 16].startswith("- v1.1010 README stale lock options (row CAL7c, ")  # from v1.1010 (row CAL7c)
    assert lines[at + 17].startswith("- v1.1023 README rotated outcomes (row OUT4b, ")  # from v1.1023 (row OUT4b)
    assert lines[at + 18].startswith("- v1.1032 README stale lock words (row DOC114, ")  # from v1.1032 (row DOC114)
    assert lines[at + 19].startswith("- v1.1034 README savings caveat (row DOC115, ")  # from v1.1034 (row DOC115)
    assert lines[at + 20].startswith("- v1.1035 README savings caveat restored (row DOC116, ")  # from v1.1035 (row DOC116)
    assert lines[at + 21].startswith("- v1.1037 the savings note in the output (row OPP3; ")  # from v1.1037 (row OPP3)
    assert lines[at + 22].startswith("- v1.1041 README cap raised (row DOC117, ")  # from v1.1041 (row DOC117)
    assert lines[at + 23].startswith("- v1.668 self-consistency minimum (row JUDGE2b, ")
    assert mine.startswith("- v1.875 README a limiter of your own (row BUDGET7b, the last part of row BUDGET7, review "
                           "iter-786 nits 1 and 2; 4.6 v1.873): ")
    for words in ("said a limit shared by many processes still needs a gateway or the provider's own; from v1.875 it "
                  "names, beside those two, a limiter of your own over a store the processes share, any object whose "
                  "`reserve`, `reserve_all` and `close` keep `RateLimiter`'s contract, as 4.6 v1.873 states",
                  "and its pointer, which names 4.6, stays as it is.",
                  "README's Limitations line keeps that budgets hold inside one process and names that limiter for "
                  "requests and tokens per window alone, since a limiter counts those and not spend, which a budget's "
                  "ledger counts in one process (4.6).",
                  "4.6 v1.873's README pointer and v1.869's room sentence (above) are restated in place",
                  "No package module, README transcript or evidence file changes."):
        assert mine.count(words) == 1, words
    assert mine.endswith(" Tests: tests/test_readme_limiter_v1_875.py.") and mine.isascii()
    assert len(mine.encode("utf-8")) <= 6_000
    design = DESIGN.read_text(encoding="utf-8")
    # the one room sentence, restated in place in v1.869's bullet: v1.875's figures until v1.885 (row DOC77) restated
    # it with its own (tests/test_readme_outage_replay_v1_885.py)
    assert design.count("Room, as of v1.") == 1 and "Room, as of v1.875: " not in design
    now = SECTION_V1_875 + ADDED_V1_885 + GROWN_V1_886 + GROWN_V1_887 + GROWN_V1_888 + GROWN_V1_898 + GROWN_V1_902 + GROWN_V1_907 + GROWN_V1_909 + GROWN_V1_927 + GROWN_V1_928 + GROWN_V1_953 + GROWN_V1_956 + GROWN_V1_1010 + GROWN_V1_1023 + GROWN_V1_1032 + GROWN_V1_1035
    assert design.count(f"Room, as of v1.1041: `## Running it in production` is {now:,} of its "
                        f"{PRODUCTION_CAP:,}-byte cap (v1.1041), {ROOM_V1_875 - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 + PRODUCTION_CAP - PRODUCTION_CAP_V1_629:,} bytes of room, which the "
                        "README words of later rows share.") == 1
    [b869] = [line for line in lines if line.startswith("- v1.869 ")]
    assert b869.count("Room, as of v1.1041: ") == 1


def test_the_changelog_holds_v1_875_and_the_status_line_no_longer_does():
    # named ..._and_its_clause_ends_the_status_line until v1.880 (row REDACT1), whose clause pushed v1.875's off
    # named ..._comes_fourth_in_the_status_line until v1.879 (row DEADLINE1c1), whose clause pushed v1.874's off
    # named ..._comes_third_in_the_status_line until v1.878 (row DEADLINE1b2), behind v1.878's, v1.877's and
    # v1.876's
    # named ..._comes_second_in_the_status_line until v1.877 (row DEADLINE1b1), behind v1.877's and v1.876's
    # named test_the_changelog_ends_with_v1_875_and_the_status_line_leads_with_it until v1.876 (row DEADLINE1a),
    # whose line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-326]
    assert last.startswith("- v1.875 (2026-12-09): spec, docs and tests (4.6, 5.2, row BUDGET7b, review iter-786 nits "
                           "1 and 2). README's paragraph on rate limits says a limit shared by many processes needs a "
                           "gateway, the provider's own, or a limiter of your own over a store they share")
    assert last.count("and the Limitations line names that limiter for requests and tokens per window") == 1
    assert last.endswith("; no package module, README transcript or evidence file changes.")
    assert "bytes" not in last and last.isascii() and len(last.encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.875 ") for line in changelog) == 1
    assert changelog[-327].startswith("- v1.874 (2026-12-09): ")
    status = next(line for line in DESIGN.read_text(encoding="utf-8").splitlines() if line.startswith("Status: "))
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")
    assert "; v1.875, " not in status and "(row BUDGET7b)" not in status  # from v1.880 (row REDACT1)
    assert status.count("; v1.") == 4 and status.isascii() and "; v1.870, " not in status
    assert "; v1.871, " not in status  # from v1.876 (row DEADLINE1a)
    assert status.endswith("v1.1194 no `exclude_models` item could name it (row WFSTEP1); earlier versions are in "
                           "CHANGELOG.md)")
