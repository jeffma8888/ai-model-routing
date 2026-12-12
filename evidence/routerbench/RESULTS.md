# RouterBench results

What `model-routing evaluate` measures on the public RouterBench outcome matrix: 11 models, 65 evals (one task each), 28,281 prompts, each with every model's recorded correctness and cost. For each eval and each of 50 seeds the prompts are split in half by a seeded hash; the router calibrates on one half at a bar and is scored on the other half, next to the oracle, the best model on the calibration half, the cheapest model and every single model (DESIGN 12.3). The file behind every number here is [results.json](results.json): the summary rows and the routed per-task rows, including, for each task, how many of the 50 seeds routed it to each model.

## Results

Routed rows: `success` is the share of correct answers over all held-out prompts of all 65 evals, `cost_usd` is the recorded cost of answering them (both averaged over the 50 seeds), `vs_best_model` is that cost divided by the cost of the best single model (`openai/gpt-4-1106-preview`), `cleared_rate` is the share of (eval, seed) cells where some model cleared the bar on calibration, and `bar_violation_rate` is the share of cleared cells whose held-out success fell below the bar. Baseline rows do not depend on the bar or the flavor.

```text
$ python evidence/routerbench/results.py --table evidence/routerbench/results.json
bar  flavor          success  cost_usd  vs_best_model  cleared_rate  bar_violation_rate
---  --------------  -------  --------  -------------  ------------  ------------------
0.6  cost_effective  0.735    8.9478    0.341          0.804         0.013
0.6  cost_blind      0.819    25.2675   0.963          0.804         0.004
0.7  cost_effective  0.761    11.7482   0.448          0.616         0.032
0.7  cost_blind      0.819    25.2675   0.963          0.616         0.010
0.8  cost_effective  0.808    23.2560   0.886          0.371         0.031
0.8  cost_blind      0.819    25.2675   0.963          0.371         0.016
0.9  cost_effective  0.819    24.9963   0.953          0.111         0.022
0.9  cost_blind      0.819    25.2675   0.963          0.111         0.022

strategy                                 success  cost_usd
---------------------------------------  -------  --------
oracle                                   0.959    1.9634
best_on_calibration                      0.819    25.0029
cheapest                                 0.276    0.4662
model:WizardLM/WizardLM-13B-V1.2         0.414    0.7042
model:anthropic/claude-instant-v1        0.595    1.9550
model:anthropic/claude-v1                0.630    19.5599
model:anthropic/claude-v2                0.633    20.2267
model:meta/code-llama-instruct-34b-chat  0.130    1.8060
model:meta/llama-2-70b-chat              0.276    2.1409
model:mistralai/mistral-7b-chat          0.276    0.4662
model:mistralai/mixtral-8x7b-chat        0.557    1.4065
model:openai/gpt-3.5-turbo-1106          0.627    2.3654
model:openai/gpt-4-1106-preview          0.821    26.2358
model:zero-one-ai/Yi-34B-Chat            0.680    1.8655
```

## Reading it

- `cost_effective` buys the cheapest model that clears the bar on each eval, not the best answer. At bar 0.6 it cleared 80.4% of cells and spent 0.341 of the best single model's cost for an overall success of 0.735 against that model's 0.821; at 0.9 only 11.1% of cells clear, the router falls back to the best available model elsewhere, and the cost ratio rises to 0.953
- `cost_blind` routes each eval to the model with the highest lower bound: success 0.819 at 0.963 of the best single model's cost at every bar, close to `best_on_calibration` (0.819 at 0.953): the same success to three decimals at 1.1% more cost
- `bar_violation_rate` for `cost_effective` runs from 0.013 to 0.032 across the four bars, next to a nominal one-sided 0.025 for a 95% Wilson bound on one model. It is a resampling estimate for this matrix (the routed model is picked among several that passed, 11 evals hold only 100 prompts, and their held-out halves run from 36 to 66 prompts over the 50 seeds, and the 50 seeds re-split one pool), not a guarantee (DESIGN 12.3, "Reading the numbers")
- The per-prompt oracle reaches 0.959 at 1.9634 USD, against at most 0.819 for a routed row. It is a hindsight bound, and routing per eval gets nowhere near it; whether per-prompt routing can is an open question this file does not answer

## Sensitivity: graded evals

By default the converter drops the six evals whose scores are not just 0 or 1 (see [README.md](README.md)). With `--pass-score 0.75` a call counts as correct when its score is at least 0.75, which brings back `grade-school-math` (7,450 prompts) and `consensus_summary` (362); the other four graded evals stay out as smaller than 100 prompts. That matrix has 67 evals, 36,093 prompts and 397,023 rows. At bar 0.8 with 50 seeds, `cost_effective` routed success is 0.796 at 0.780 of the cost of the best single model (`openai/gpt-4-1106-preview`, 0.790), cleared_rate 0.364 and bar_violation_rate 0.033; `cost_blind` reaches 0.805 at 0.815 with bar_violation_rate 0.018. The 0.75 threshold is a choice, not something the dataset defines.

## Panel bound

`model-routing evaluate --panel-oracle-k 3` (DESIGN 12.3 v1.910, 12.4 v1.912) prints, after each bar and flavor's table, a bound on a panel of 3 models, here at the bars and the 50 seeds of the tables above. In each (eval, seed) cell where at least 3 models pass the bar on the calibration half, the 3 cheapest of them by mean calibration cost are the panel; a held-out prompt counts as correct when any member answered it right, and every member's recorded cost is charged. `routed`, `oracle` and `best_on_calibration` are scored on the same cells and prompts.

- Only the cells with 3 passing models count (`cells`), so each bar has its own: 1,810 of the 3,250 (65 evals, 50 seeds) at bar 0.6, 854 at 0.7, 288 at 0.8 and 50 at 0.9
- `success` and `cost_per_item_usd` are per prompt, pooled over the held-out prompts of those cells, not means over seeds, so no row here compares with the tables above
- It is a bound and never a panel to deploy: it picks a member's own answer with hindsight, and its cost is the 3 members' calls alone, with no judge's call, so a real panel of these members costs more. A real panel's judge writes a new answer that the dataset has not scored, and a race needs its timing and every billed output, so `real_panel` and `race` are `unavailable`
- `members` counts the cells whose panel holds each model, so its counts sum to 3 times `cells`; the panel does not depend on the flavor, so at each bar the two blocks differ only in `routed`
- At bar 0.7 the bound is 0.941 at 0.000542 USD a prompt against 0.940 at 0.001128 for `best_on_calibration`, at less than half its cost. At bar 0.8 it is 0.952 at 0.000702, below `best_on_calibration`'s 0.958 at 0.000872; at bar 0.6 0.922 at 0.002246, above its 0.870 but at more cost (0.001616); and at bar 0.9, where the same 3 models are the panel of all 50 cells, 1.000 at 0.000337 against its 0.991 at 0.000111

The 8 panel blocks of that command's output, in its order, each printed after its bar and flavor's table, which is left out here:

```text
bar 0.6, cost_effective, panel oracle k=3
strategy             success  cost_per_item_usd
-------------------  -------  -----------------
panel_oracle         0.922    0.002246
routed               0.758    0.000134
oracle               0.979    0.000112
best_on_calibration  0.870    0.001616
cells: 1810, pooled over their held-out items, not the table above's means over seeds
members: WizardLM/WizardLM-13B-V1.2 128, anthropic/claude-instant-v1 733, anthropic/claude-v1 239, anthropic/claude-v2 162, mistralai/mistral-7b-chat 50, mistralai/mixtral-8x7b-chat 1558, openai/gpt-3.5-turbo-1106 783, openai/gpt-4-1106-preview 220, zero-one-ai/Yi-34B-Chat 1557
real_panel: unavailable, race: unavailable

bar 0.6, cost_blind, panel oracle k=3
strategy             success  cost_per_item_usd
-------------------  -------  -----------------
panel_oracle         0.922    0.002246
routed               0.870    0.001631
oracle               0.979    0.000112
best_on_calibration  0.870    0.001616
cells: 1810, pooled over their held-out items, not the table above's means over seeds
members: WizardLM/WizardLM-13B-V1.2 128, anthropic/claude-instant-v1 733, anthropic/claude-v1 239, anthropic/claude-v2 162, mistralai/mistral-7b-chat 50, mistralai/mixtral-8x7b-chat 1558, openai/gpt-3.5-turbo-1106 783, openai/gpt-4-1106-preview 220, zero-one-ai/Yi-34B-Chat 1557
real_panel: unavailable, race: unavailable

bar 0.7, cost_effective, panel oracle k=3
strategy             success  cost_per_item_usd
-------------------  -------  -----------------
panel_oracle         0.941    0.000542
routed               0.839    0.000082
oracle               0.987    0.000062
best_on_calibration  0.940    0.001128
cells: 854, pooled over their held-out items, not the table above's means over seeds
members: WizardLM/WizardLM-13B-V1.2 50, anthropic/claude-instant-v1 276, anthropic/claude-v1 208, anthropic/claude-v2 60, mistralai/mistral-7b-chat 50, mistralai/mixtral-8x7b-chat 716, openai/gpt-3.5-turbo-1106 412, openai/gpt-4-1106-preview 162, zero-one-ai/Yi-34B-Chat 628
real_panel: unavailable, race: unavailable

bar 0.7, cost_blind, panel oracle k=3
strategy             success  cost_per_item_usd
-------------------  -------  -----------------
panel_oracle         0.941    0.000542
routed               0.940    0.001173
oracle               0.987    0.000062
best_on_calibration  0.940    0.001128
cells: 854, pooled over their held-out items, not the table above's means over seeds
members: WizardLM/WizardLM-13B-V1.2 50, anthropic/claude-instant-v1 276, anthropic/claude-v1 208, anthropic/claude-v2 60, mistralai/mistral-7b-chat 50, mistralai/mixtral-8x7b-chat 716, openai/gpt-3.5-turbo-1106 412, openai/gpt-4-1106-preview 162, zero-one-ai/Yi-34B-Chat 628
real_panel: unavailable, race: unavailable

bar 0.8, cost_effective, panel oracle k=3
strategy             success  cost_per_item_usd
-------------------  -------  -----------------
panel_oracle         0.952    0.000702
routed               0.866    0.000062
oracle               0.991    0.000046
best_on_calibration  0.958    0.000872
cells: 288, pooled over their held-out items, not the table above's means over seeds
members: WizardLM/WizardLM-13B-V1.2 50, anthropic/claude-instant-v1 3, anthropic/claude-v1 106, anthropic/claude-v2 17, mistralai/mistral-7b-chat 50, mistralai/mixtral-8x7b-chat 231, openai/gpt-3.5-turbo-1106 185, openai/gpt-4-1106-preview 53, zero-one-ai/Yi-34B-Chat 169
real_panel: unavailable, race: unavailable

bar 0.8, cost_blind, panel oracle k=3
strategy             success  cost_per_item_usd
-------------------  -------  -----------------
panel_oracle         0.952    0.000702
routed               0.959    0.000944
oracle               0.991    0.000046
best_on_calibration  0.958    0.000872
cells: 288, pooled over their held-out items, not the table above's means over seeds
members: WizardLM/WizardLM-13B-V1.2 50, anthropic/claude-instant-v1 3, anthropic/claude-v1 106, anthropic/claude-v2 17, mistralai/mistral-7b-chat 50, mistralai/mixtral-8x7b-chat 231, openai/gpt-3.5-turbo-1106 185, openai/gpt-4-1106-preview 53, zero-one-ai/Yi-34B-Chat 169
real_panel: unavailable, race: unavailable

bar 0.9, cost_effective, panel oracle k=3
strategy             success  cost_per_item_usd
-------------------  -------  -----------------
panel_oracle         1.000    0.000337
routed               0.996    0.000059
oracle               1.000    0.000059
best_on_calibration  0.991    0.000111
cells: 50, pooled over their held-out items, not the table above's means over seeds
members: WizardLM/WizardLM-13B-V1.2 50, mistralai/mistral-7b-chat 50, mistralai/mixtral-8x7b-chat 50
real_panel: unavailable, race: unavailable

bar 0.9, cost_blind, panel oracle k=3
strategy             success  cost_per_item_usd
-------------------  -------  -----------------
panel_oracle         1.000    0.000337
routed               0.991    0.001012
oracle               1.000    0.000059
best_on_calibration  0.991    0.000111
cells: 50, pooled over their held-out items, not the table above's means over seeds
members: WizardLM/WizardLM-13B-V1.2 50, mistralai/mistral-7b-chat 50, mistralai/mixtral-8x7b-chat 50
real_panel: unavailable, race: unavailable
```

[panel.json](panel.json) holds the 8 rows these blocks print, and its `--table` line below prints them byte for byte; the `evidence` workflow reruns these commands on GitHub and fails if `panel.json` changes by a byte (`DESIGN.md` 12.13, v1.915). `tests/test_evidence_routerbench_panel.py` checks their layout and sums, and with `ROUTERBENCH_PKL` set rebuilds them from the pinned file, as `tests/test_evidence_routerbench_panel_file.py` does the file. They come from:

```bash
python -m pip install -e ".[evidence]"
python evidence/routerbench/convert.py --out routerbench-matrix.jsonl
model-routing evaluate --outcomes routerbench-matrix.jsonl --bar 0.6 0.7 0.8 0.9 --seeds 50 --panel-oracle-k 3
python evidence/routerbench/panel.py --matrix routerbench-matrix.jsonl --out evidence/routerbench/panel.json
python evidence/routerbench/panel.py --table evidence/routerbench/panel.json
```

## Caveats

- The models date from 2023 and the costs are the ones the dataset recorded, at that time's prices
- A task is one eval (`eval_name`), so this is routing per task, not per prompt
- Most evals are MMLU subjects (57 of the 65), so the overall rows mostly measure MMLU
- By default the converter drops graded evals (scores other than 0 and 1, such as `grade-school-math`) and evals with fewer than 100 prompts, keeping 65 of the 86; the sensitivity run above keeps the graded ones at a stated pass score
- The dataset card states no licence for the data; the RouterBench code is MIT licensed. Source, pinned revision and sha256 are in [README.md](README.md)

## Regenerate

```bash
python -m pip install -e ".[evidence]"
python evidence/routerbench/convert.py --out routerbench-matrix.jsonl
model-routing evaluate --outcomes routerbench-matrix.jsonl --bar 0.6 0.7 0.8 0.9 --seeds 50 --json > routerbench-evaluate.json
python evidence/routerbench/results.py --evaluate routerbench-evaluate.json --out evidence/routerbench/results.json
python evidence/routerbench/results.py --table evidence/routerbench/results.json
```

The evaluate step takes about 11 seconds on one laptop core and its output is about 2.7 MB, which is why only the summary and the routed per-task rows are committed. Two runs give byte-identical files. The sensitivity numbers come from:

```bash
python evidence/routerbench/convert.py --out routerbench-matrix-p075.jsonl --pass-score 0.75
model-routing evaluate --outcomes routerbench-matrix-p075.jsonl --bar 0.8 --seeds 50
```

## Under a request limit

[rate-limits.json](rate-limits.json) replays the held-out prompts of seed 0, 13,992 calls over the 65 evals, through the library's executor (`Executor.call`, DESIGN 12.33): each eval is routed on its calibration half as above, with up to 2 fallbacks, and the calls go in one shuffled order, one every 0.1 seconds on a fake clock, through one rate limiter with a 60-second window that every eval shares. Every answer is accepted, so only the limiter moves a call down its route. The unlimited replay runs first; then every model's requests-per-minute limit (`rpm_limit`) is set to 100%, 50% and 25% of the most calls the unlimited replay sent it in any window, rounded down and at least 1.

`limit_share` is that share (`-` for the unlimited replay); `success` is the share of all calls answered right, a call refused whole (every entry of its route refused) counted wrong at no cost; `success_range` is the lowest and highest `success` of the row over seeds 0 to 4; `answered_success` is the share right among the calls answered; `cost_usd` is the recorded cost of the answered calls; `moved_share` is the share answered by a fallback, `refused_share` the share refused whole and `refused_range` its lowest and highest over the same seeds. Every other column is seed 0's.

```text
$ python evidence/routerbench/rate_limits.py --table evidence/routerbench/rate-limits.json
bar  flavor          limit_share  success  success_range  answered_success  cost_usd  moved_share  refused_share  refused_range
---  --------------  -----------  -------  -------------  ----------------  --------  -----------  -------------  -------------
0.6  cost_effective  -            0.733    0.729..0.739   0.733             7.8755    0.000        0.000          0.000..0.000
0.6  cost_effective  1.0          0.733    0.729..0.739   0.733             7.8755    0.000        0.000          0.000..0.000
0.6  cost_effective  0.5          0.631    0.497..0.631   0.706             10.3408   0.367        0.107          0.107..0.329
0.6  cost_effective  0.25         0.534    0.327..0.534   0.685             10.1614   0.526        0.220          0.220..0.560
0.6  cost_blind      -            0.824    0.818..0.824   0.824             25.4002   0.000        0.000          0.000..0.000
0.6  cost_blind      1.0          0.824    0.818..0.824   0.824             25.4002   0.000        0.000          0.000..0.000
0.6  cost_blind      0.5          0.709    0.532..0.709   0.783             15.0090   0.401        0.094          0.094..0.337
0.6  cost_blind      0.25         0.649    0.360..0.649   0.758             9.7722    0.599        0.145          0.145..0.535
0.7  cost_effective  -            0.760    0.759..0.764   0.760             12.0435   0.000        0.000          0.000..0.000
0.7  cost_effective  1.0          0.760    0.759..0.764   0.760             12.0435   0.000        0.000          0.000..0.000
0.7  cost_effective  0.5          0.495    0.465..0.515   0.746             7.8283    0.227        0.337          0.310..0.380
0.7  cost_effective  0.25         0.316    0.255..0.341   0.736             4.9648    0.218        0.570          0.526..0.654
0.7  cost_blind      -            0.824    0.818..0.824   0.824             25.4002   0.000        0.000          0.000..0.000
0.7  cost_blind      1.0          0.824    0.818..0.824   0.824             25.4002   0.000        0.000          0.000..0.000
0.7  cost_blind      0.5          0.688    0.514..0.688   0.769             15.4080   0.389        0.105          0.105..0.350
0.7  cost_blind      0.25         0.618    0.338..0.618   0.735             10.4888   0.584        0.160          0.160..0.549
0.8  cost_effective  -            0.814    0.805..0.814   0.814             24.0217   0.000        0.000          0.000..0.000
0.8  cost_effective  1.0          0.814    0.805..0.814   0.814             24.0217   0.000        0.000          0.000..0.000
0.8  cost_effective  0.5          0.549    0.481..0.555   0.757             15.4531   0.231        0.276          0.274..0.379
0.8  cost_effective  0.25         0.395    0.272..0.404   0.712             11.1349   0.306        0.445          0.439..0.636
0.8  cost_blind      -            0.824    0.818..0.824   0.824             25.4002   0.000        0.000          0.000..0.000
0.8  cost_blind      1.0          0.824    0.818..0.824   0.824             25.4002   0.000        0.000          0.000..0.000
0.8  cost_blind      0.5          0.587    0.510..0.587   0.764             15.2324   0.264        0.232          0.232..0.355
0.8  cost_blind      0.25         0.463    0.340..0.463   0.719             10.1284   0.388        0.356          0.356..0.567
0.9  cost_effective  -            0.824    0.817..0.824   0.824             25.3705   0.000        0.000          0.000..0.000
0.9  cost_effective  1.0          0.824    0.817..0.824   0.824             25.3705   0.000        0.000          0.000..0.000
0.9  cost_effective  0.5          0.704    0.527..0.704   0.751             15.1055   0.430        0.062          0.062..0.319
0.9  cost_effective  0.25         0.644    0.356..0.644   0.709             10.0593   0.650        0.092          0.092..0.504
0.9  cost_blind      -            0.824    0.818..0.824   0.824             25.4002   0.000        0.000          0.000..0.000
0.9  cost_blind      1.0          0.824    0.818..0.824   0.824             25.4002   0.000        0.000          0.000..0.000
0.9  cost_blind      0.5          0.701    0.535..0.701   0.751             15.4640   0.429        0.067          0.067..0.307
0.9  cost_blind      0.25         0.638    0.367..0.638   0.711             10.5597   0.641        0.103          0.103..0.485
```

- The 100% rows are the unlimited ones: a limit at each model's peak moves no call, and the script raises an error if one does. The unlimited rows are `evaluate`'s routed success and cost at seed 0, so they differ from the 50-seed means above (`cost_blind` 0.824 here, 0.819 there)
- At 50%, bar 0.8 `cost_effective` falls from 0.814 to 0.549, with 23.1% of calls moved and 27.6% refused whole; the lowest `success` at 25% at seed 0 is 0.316 (bar 0.7 `cost_effective`, 57.0% refused whole)
- `success` is a floor, since a caller would queue or retry a refused call; over the answered calls alone the lowest at seed 0 is 0.685 (bar 0.6 `cost_effective` at 25%)
- Each limit is sized to the calls the unlimited replay sent the model, the first entries of its routes, with no room for calls moved to it. The shuffled stream makes each peak nearly steady load: a 60-second window holds 600 calls and `openai/gpt-4-1106-preview`'s peak under `cost_blind` is 597, so the 50% rows halve steady demand rather than clip a burst
- A model the unlimited replay never called gets no limit, while one that led only a few calls gets almost none: under `cost_blind`, `openai/gpt-3.5-turbo-1106` has a peak of 7, so limits of 3 and 1
- Over the 5 seeds 0 to 4, each with its own split, order and limits (13,992 to 14,149 held-out calls), bar 0.8 `cost_effective` at 50% ranges 0.481 to 0.555 in `success`, with 27.4% to 37.9% refused whole, and bar 0.7 `cost_effective` at 25% 0.255 to 0.341; the widest `success` range of any row is 0.289 (bar 0.6 `cost_blind` at 25%); seed 0's `success` is the highest of its range, and its `refused_share` the lowest, in 12 of the 16 limited rows, every `cost_blind` one among them: seed 0's `cost_blind` limits name only 3 of the 11 models, and a model with no limit takes every call moved to it (DESIGN 12.33 v1.845 gives the other seeds' counts)

Regenerate (the `evidence` workflow reruns these commands on GitHub and fails if `rate-limits.json` changes by a byte, `DESIGN.md` 12.13, v1.825):

```bash
python -m pip install -e ".[evidence]"
python evidence/routerbench/convert.py --out routerbench-matrix.jsonl
python evidence/routerbench/rate_limits.py --matrix routerbench-matrix.jsonl --out evidence/routerbench/rate-limits.json
python evidence/routerbench/rate_limits.py --table evidence/routerbench/rate-limits.json
```

## While one model is down

[outage.json](outage.json) replays the held-out prompts of seed 0, 13,992 calls over the 65 evals, through the executor as the request-limit replay above does, with no rate limiter, while one model is down (`evidence/routerbench/outage.py`, DESIGN 12.36): for each bar and flavor the down model is the one the unlimited replay's routed calls use most, and every call to it fails with a provider error from call 3,498 to call 10,493, the middle half of the shuffled order (699.6 seconds at one call every 0.1 seconds), while every other model answers every call. Each eval keeps the replay's routes, fallbacks and order, and has its own executor, as it has its own router. Each bar and flavor runs once with no health rule and once with the executor's rule at `open_after_errors` 3 and `open_for_s` 60: after 3 failed calls to the model in a row, an eval's executor skips it for 60 seconds, then tries it again on the next call that reaches it.

`rule` is the health rule's `open_after_errors` (`-` for no rule); `no_outage_success` is the unlimited row's `success` in the table above, with no model down; `success` is the share of all calls answered right, a call no entry of its route answered counted wrong at no cost, and `success_range` its lowest and highest over seeds 0 to 4; `failed_calls` counts the provider calls that failed, `calls_moved` the calls a fallback answered and `failed_whole` the calls that failed whole, and `failed_range` and `moved_range` are the lowest and highest of the first two over the same seeds. Every other column is seed 0's.

```text
$ python evidence/routerbench/outage.py --table evidence/routerbench/outage.json
bar  flavor          rule  no_outage_success  success  success_range  failed_calls  failed_range  calls_moved  moved_range  failed_whole
---  --------------  ----  -----------------  -------  -------------  ------------  ------------  -----------  -----------  ------------
0.6  cost_effective  -     0.733              0.713    0.706..0.720   2696          2577..3049    2696         2577..3049   0
0.6  cost_effective  3     0.733              0.712    0.707..0.719   65            28..82        2804         2664..3145   0
0.6  cost_blind      -     0.824              0.720    0.701..0.720   6908          6712..6908    5785         5290..5785   1123
0.6  cost_blind      3     0.824              0.714    0.697..0.714   721           648..721      6049         5447..6049   1175
0.7  cost_effective  -     0.760              0.658    0.652..0.667   2865          2759..2865    1447         1302..1447   1418
0.7  cost_effective  3     0.760              0.652    0.647..0.663   469           427..469      1506         1353..1506   1508
0.7  cost_blind      -     0.824              0.693    0.680..0.700   6908          6712..6908    5490         5176..5542   1418
0.7  cost_blind      3     0.824              0.686    0.674..0.697   721           648..721      5716         5335..5716   1508
0.8  cost_effective  -     0.814              0.579    0.565..0.579   6149          5790..6149    2859         2379..2859   3290
0.8  cost_effective  3     0.814              0.570    0.556..0.570   658           552..658      3002         2469..3002   3416
0.8  cost_blind      -     0.824              0.585    0.570..0.585   6908          6712..6908    3618         3203..3618   3290
0.8  cost_blind      3     0.824              0.576    0.560..0.576   721           648..721      3808         3337..3808   3416
0.9  cost_effective  -     0.824              0.710    0.700..0.712   6908          6702..6908    6096         5845..6096   812
0.9  cost_effective  3     0.824              0.704    0.695..0.708   721           648..721      6364         6053..6364   860
0.9  cost_blind      -     0.824              0.710    0.701..0.712   6908          6712..6908    6096         5865..6096   812
0.9  cost_blind      3     0.824              0.704    0.696..0.709   721           648..721      6364         6053..6364   860
```

- With no rule, the outage lowers `success` in every row: the most at bar 0.8 `cost_blind`, from 0.824 to 0.585, with 3,290 calls failed whole, the stretch calls whose route has no fallback; the least at bar 0.6 `cost_effective`, from 0.733 to 0.713, where `zero-one-ai/Yi-34B-Chat` is down and every call to it moves to a fallback
- With the rule, the failed provider calls of a row fall from between 2,696 and 6,908 to between 65 and 721 at seed 0, at most 3 for each opening, yet `success` is lower than with no rule in all 8 blocks, by 12 to 135 right answers, `calls_moved` is higher in every block, and `failed_whole` in each block where any call fails whole: here a failed call costs nothing, so the rule saves nothing the table shows, while its openings outlast the stretch
- A failed provider call costs nothing here and takes no time, an assumption of the replay, not evidence that providers never charge for one or answer an error at once: the rule spares up to 6,187 of a row's 6,908 failed calls (in 5 of the 8 blocks, bar 0.6 `cost_blind` the first), and a real provider's charge or wait for each would be the rule's gain
- Each eval's executor keeps its own health table, so the rule models detection per eval, 65 tables each opening on its own 3 errors, not a breaker shared across a provider, which would open on the first 3 errors of any eval and skip the model for all of them
- An opening can last up to 60 seconds, 600 calls at this rate, past the stretch's end, moving or failing calls the recovered model would answer: the rule's cost in this replay
- `calls_moved` and `failed_whole` count the whole replay, not the stretch alone; with no rule every moved or whole-failed call is a stretch call routed first to the down model, so in each such row they sum to its `failed_calls`
- Over seeds 0 to 4 (13,992 to 14,149 held-out calls, each seed with its own split, order and stretch) each row's down model is the same at every seed, and the widest `success` range of any row is 0.022 (bar 0.7 `cost_blind`, with the rule)

Regenerate (the `evidence` workflow reruns these commands on GitHub and fails if `outage.json` changes by a byte, `DESIGN.md` 12.13, v1.868):

```bash
python -m pip install -e ".[evidence]"
python evidence/routerbench/convert.py --out routerbench-matrix.jsonl
python evidence/routerbench/outage.py --matrix routerbench-matrix.jsonl --out evidence/routerbench/outage.json
python evidence/routerbench/outage.py --table evidence/routerbench/outage.json
```
