# LLMRouterBench results

What `model-routing evaluate` measures on the public LLMRouterBench records: 13 API models from 2025, each scored on the same items of 9 benchmarks, each benchmark one routing task (`aime` 60 items, `arc-agi` 400, `arenahard` 749, `gpqa` 198, `hle` 2,157, `livecodebench` 1,055, `livemathbench` 121, `mmlupro` 3,000 and `simpleqa` 4,326, 12,066 in all), a success when the record's score is 1 and the record's own `cost` as the cost of the call. See [README.md](README.md) for what the converter reads, keeps and drops, and DESIGN 12.19 for this file's contract. For each of 50 seeds the items of each task are split in half by a seeded hash; the router calibrates on one half at a bar and is scored on the other half, next to the oracle, the best model on the calibration half, the cheapest model and every single model (DESIGN 12.3). The file behind every number here is [results.json](results.json): the summary rows and the routed per-task rows, including how many of the 50 seeds routed to each model. It is made by the RouterBench results script, `evidence/routerbench/results.py`, which does not depend on the dataset.

The bars run from 0.1 to 0.8, every tenth strictly inside the span of the per-task, per-model success rates on all items, which runs from 0.036 (`deepseek/deepseek-v3-0324` on `hle`, 78 of 2,157) to 0.883 (`openai/gpt-5` on `aime`, 53 of 60). With nine tasks the span is taken over every (task, model) pair, so at each bar some model of some task is on each side of it.

## Source and licence

- Dataset: https://huggingface.co/datasets/NPULH/LLMRouterBench, pinned revision [`b95870f9e60c589e82f7972c91ffa8de9ca89f85`](https://huggingface.co/datasets/NPULH/LLMRouterBench/tree/b95870f9e60c589e82f7972c91ffa8de9ca89f85), one file `bench-release.tar.gz`, 1,283,503,080 bytes, sha256 `b79f8cde1a6f029c2efa663a3a3b6f7748defb22341fe59f328cebef6648c8f1`
- Licence: MIT, as the dataset's LICENSE file states, with the line "Copyright (c) 2025-2026 LLMRouterBench contributors" and this scope paragraph: "This license applies to the original code and benchmark data contributions of LLMRouterBench, to the extent of the contributors' rights. Third-party datasets, code, and other incorporated materials retain their original licenses." The benchmarks' own questions are such third-party material, and this repo keeps none of them (see [README.md](README.md))

## Results

Routed rows: `success` is the share of held-out items whose record scored 1, pooled over the nine tasks, `cost_usd` is the recorded cost of those calls (both averaged over the 50 seeds), `vs_best_model` is that cost divided by the cost of the best single model (`google/gemini-2.5-pro`), `cleared_rate` is the share of the 450 (task, seed) cells where some model cleared the bar on the calibration half, and `bar_violation_rate` is the share of cleared cells whose held-out success fell below the bar. Baseline rows do not depend on the bar or the flavor.

```text
$ python evidence/routerbench/results.py --table evidence/llmrouterbench/results.json
bar  flavor          success  cost_usd  vs_best_model  cleared_rate  bar_violation_rate
---  --------------  -------  --------  -------------  ------------  ------------------
0.1  cost_effective  0.553    39.4802   0.108          0.944         0.000
0.1  cost_blind      0.615    173.4190  0.473          0.944         0.000
0.2  cost_effective  0.576    86.9437   0.237          0.944         0.000
0.2  cost_blind      0.615    173.4190  0.473          0.944         0.000
0.3  cost_effective  0.580    97.9296   0.267          0.833         0.000
0.3  cost_blind      0.615    173.4190  0.473          0.833         0.000
0.4  cost_effective  0.580    97.9296   0.267          0.831         0.000
0.4  cost_blind      0.615    173.4190  0.473          0.831         0.000
0.5  cost_effective  0.581    97.9935   0.267          0.722         0.000
0.5  cost_blind      0.615    173.4190  0.473          0.722         0.000
0.6  cost_effective  0.586    113.9149  0.311          0.598         0.026
0.6  cost_blind      0.615    173.4190  0.473          0.598         0.000
0.7  cost_effective  0.598    129.3241  0.353          0.433         0.067
0.7  cost_blind      0.615    173.4190  0.473          0.433         0.021
0.8  cost_effective  0.606    154.0269  0.420          0.256         0.078
0.8  cost_blind      0.615    173.4190  0.473          0.256         0.078

strategy                                  success  cost_usd
----------------------------------------  -------  --------
oracle                                    0.821    33.6900
best_on_calibration                       0.615    171.3368
cheapest                                  0.530    3.3909
model:anthropic/claude-sonnet-4           0.374    51.2358
model:deepseek/deepseek-r1-0528           0.473    82.4778
model:deepseek/deepseek-v3-0324           0.409    4.1138
model:deepseek/deepseek-v3.1-terminus     0.432    5.4773
model:google/gemini-2.5-flash             0.426    51.2620
model:google/gemini-2.5-pro               0.592    366.3999
model:internlm/intern-s1                  0.370    17.4013
model:moonshotai/kimi-k2-0905             0.437    7.9007
model:openai/gpt-5                        0.591    191.4699
model:openai/gpt-5-chat                   0.471    26.5507
model:qwen/qwen3-235b-a22b-2507           0.539    4.8886
model:qwen/qwen3-235b-a22b-thinking-2507  0.522    42.3711
model:z-ai/glm-4.6                        0.438    101.1528
```

Routed rows beat these single models on both counts: `anthropic/claude-sonnet-4` (by bar 0.1 `cost_effective`); `deepseek/deepseek-r1-0528` (by bar 0.1 `cost_effective`); `google/gemini-2.5-flash` (by bar 0.1 `cost_effective`); `google/gemini-2.5-pro` (by bar 0.1 `cost_blind`, bar 0.2 `cost_blind`, bar 0.3 `cost_blind`, bar 0.4 `cost_blind`, bar 0.5 `cost_blind`, bar 0.6 `cost_blind`, bar 0.7 `cost_effective`, bar 0.7 `cost_blind`, bar 0.8 `cost_effective`, bar 0.8 `cost_blind`); `openai/gpt-5` (by bar 0.1 `cost_blind`, bar 0.2 `cost_blind`, bar 0.3 `cost_blind`, bar 0.4 `cost_blind`, bar 0.5 `cost_blind`, bar 0.6 `cost_blind`, bar 0.7 `cost_effective`, bar 0.7 `cost_blind`, bar 0.8 `cost_effective`, bar 0.8 `cost_blind`); `qwen/qwen3-235b-a22b-thinking-2507` (by bar 0.1 `cost_effective`); `z-ai/glm-4.6` (by bar 0.1 `cost_effective`, bar 0.2 `cost_effective`, bar 0.3 `cost_effective`, bar 0.4 `cost_effective`, bar 0.5 `cost_effective`).

## Reading it

- `cost_effective`: At bar 0.1 a model clears on 425 of the 450 (task, seed) cells: on all 50 seeds of every task but `aime`, and on 25 of `aime`'s. The `aime` calibration half holds 22 to 42 of its 60 items over the 50 seeds and is under `min_samples` 30 on 25 of them, where no model can clear (DESIGN 12.3), so its uncleared cells are those seeds; there the router takes the best model available on the calibration half. At bar 0.1 the router spends 0.108 of the best single model's cost for a held-out success of 0.553, against 0.592 for that model (`google/gemini-2.5-pro`). Always calling the cheapest model, `deepseek/deepseek-v3-0324`, reaches 0.409 at 4.1138 USD, so at bar 0.1 the router pays 9.6 times as much for more held-out success. As the bar rises fewer cells clear and the cost rises: at bar 0.8 it reaches 0.606 at 0.420 of the best single model's cost
- `cost_blind` reaches 0.615 at 0.473 of the best single model's cost at every bar, 0.0223 above that model's held-out success, against `best_on_calibration`'s 0.615 at 0.468. Routing per task is what pays here: at bar 0.1 it routes every seed of `arc-agi`, `hle`, `livecodebench` and `mmlupro` to `openai/gpt-5`, which is about as good as `google/gemini-2.5-pro` over all items and costs about half as much, while the other 5 tasks split their seeds among two or more models
- Against the in-sample gain: research/datasets.md finds, on all 12,066 items, that each task's own best model reaches 0.0250 more success than `google/gemini-2.5-pro`. The 0.0223 is 0.89 of the in-sample gain of 0.0250, though the two are measured on different items (the held-out halves here, all items there), so read it as most of the gain surviving the split, not as an exact share
- Bar violations: 0.026 at bar 0.6 (`cost_effective`) is 7 of the 269 cells that cleared, 0.067 at bar 0.7 (`cost_effective`) is 13 of the 195 cells that cleared, 0.078 at bar 0.8 (`cost_effective`) is 9 of the 115 cells that cleared, 0.021 at bar 0.7 (`cost_blind`) is 4 of the 195 cells that cleared and 0.078 at bar 0.8 (`cost_blind`) is 9 of the 115 cells that cleared, against a nominal one-sided 0.025 for the 0.95 Wilson bound. Read them as resampling estimates on held-out halves, not as a guarantee (DESIGN 12.3)
- The per-item oracle reaches 0.821 at 33.6900 USD, while the highest routed success of either flavor at any bar is 0.615: on many items some model succeeds where the one routed to that task fails, and routing per benchmark, not per prompt, cannot pick per item
- Half scores: the four `arenahard` folders are scored by a model judge, and 2,144 kept `arenahard` cells score 0.5. A 0.5 is not a full success, so each counts as a miss (DESIGN 12.18); a run that counts it as a success is not made yet
- The 13 models date from 2025. Each cost is the record's own: summed per model it is 0.853 to 1.502 times the dataset README's price list applied to the same token counts (DESIGN 12.18), so it is a recorded cost from a price table the files do not name, never a list price from `models.json`, which has none of these models
- Dropped by the converter, so not in these numbers: `arenahard_coding`, `arenahard_creative_writing` and `arenahard_math` (their questions are those of `arenahard`), and `humaneval`, `swe-bench` and `tau2`, each lacking a pool model (see [README.md](README.md))
- Size: the committed file, 139,115 bytes, holds only the summary and the routed per-task rows (DESIGN 12.7)

## Regenerate

```bash
python -m pip install -e .
python evidence/llmrouterbench/convert.py --out llmrouterbench-matrix.jsonl
model-routing evaluate --outcomes llmrouterbench-matrix.jsonl --bar 0.1 0.2 0.3 0.4 0.5 0.6 0.7 0.8 --seeds 50 --json > llmrouterbench-evaluate.json
python evidence/routerbench/results.py --evaluate llmrouterbench-evaluate.json --out evidence/llmrouterbench/results.json
python evidence/routerbench/results.py --table evidence/llmrouterbench/results.json
```

The converter downloads the pinned file (about 1.28 GB) into `~/.cache/ai-model-routing-evidence/llmrouterbench/` on its first run and checks it against its pinned size and sha256; verifying, reading and converting it takes about 13 seconds once it is cached.

## Panel bound

`model-routing evaluate --panel-oracle-k 3` (DESIGN 12.3 v1.910, 12.4 v1.912) prints, after each bar and flavor's table, a bound on a panel of 3 models, here at the 8 bars and the 50 seeds of the table above, as RouterBench's RESULTS.md does at its 4 bars. In each (task, seed) cell where at least 3 models pass the bar on the calibration half, the 3 cheapest of them by mean calibration cost are the panel; a held-out item counts as correct when any member's record scored 1 (a 0.5 is a miss, as above), and every member's recorded cost is charged. `routed`, `oracle` and `best_on_calibration` are scored on the same cells and items.

- Only the cells with 3 passing models count (`cells`), so each bar has its own: 425 of the 450 (9 tasks, 50 seeds) at bar 0.1, 346 at 0.2, 325 at 0.3, 325 at 0.4, 275 at 0.5, 220 at 0.6, 156 at 0.7 and 51 at 0.8
- `success` and `cost_per_item_usd` are per item, pooled over the held-out items of those cells, not means over seeds, so no row here compares with the table above
- It is a bound and never a panel to deploy: it picks a member's own answer with hindsight, and its cost is the 3 members' recorded costs alone, with no judge's call, so a real panel of these members costs more. A real panel's judge writes a new answer that the dataset has not scored, and a race needs its timing and every billed output, so `real_panel` and `race` are `unavailable`
- `members` counts the cells whose panel holds each model, so its counts sum to 3 times `cells`; the panel does not depend on the flavor, so at each bar the two blocks differ only in `routed`
- Beside `best_on_calibration` on the same cells, success and USD an item: at bar 0.1 the bound is 0.680 at 0.027868 against 0.614 at 0.028308, at 0.2 0.762 at 0.006372 against 0.695 at 0.017971, at 0.3 0.791 at 0.002906 against 0.698 at 0.015906, at 0.4 0.814 at 0.006928 against 0.698 at 0.015906, at 0.5 0.866 at 0.003540 against 0.836 at 0.025750, at 0.6 0.871 at 0.005072 against 0.863 at 0.024533, at 0.7 0.905 at 0.028133 against 0.870 at 0.023756, and at 0.8 0.906 at 0.006926 against 0.875 at 0.012093. Its success is the higher at all 8 bars, by 0.008 (bar 0.6) to 0.116 (bar 0.4), and its cost the lower at all but bar 0.7
- Beside RouterBench's bound ([its RESULTS.md](../routerbench/RESULTS.md#panel-bound)), at the three bars both files hold: at bar 0.6 the bound costs more than `best_on_calibration` there (0.002246 against 0.001616) and less here; at 0.7 less there (0.000542 against 0.001128) and more here; and at 0.8 its success is lower there (0.952 against 0.958) and higher here. So whether the bound on a panel of the 3 cheapest passing models is above the best model on calibration, and at what cost, depends on the matrix and the bar; neither bound prices the judge a real panel needs

The 16 panel blocks of that command's output, in its order, each printed after its bar and flavor's table, which is left out here:

```text
bar 0.1, cost_effective, panel oracle k=3
strategy             success  cost_per_item_usd
-------------------  -------  -----------------
panel_oracle         0.680    0.027868
routed               0.552    0.006396
oracle               0.820    0.005575
best_on_calibration  0.614    0.028308
cells: 425, pooled over their held-out items, not the table above's means over seeds
members: anthropic/claude-sonnet-4 22, deepseek/deepseek-r1-0528 59, deepseek/deepseek-v3-0324 319, deepseek/deepseek-v3.1-terminus 307, google/gemini-2.5-flash 14, moonshotai/kimi-k2-0905 50, openai/gpt-5 50, openai/gpt-5-chat 25, qwen/qwen3-235b-a22b-2507 350, qwen/qwen3-235b-a22b-thinking-2507 29, z-ai/glm-4.6 50
real_panel: unavailable, race: unavailable

bar 0.1, cost_blind, panel oracle k=3
strategy             success  cost_per_item_usd
-------------------  -------  -----------------
panel_oracle         0.680    0.027868
routed               0.614    0.028570
oracle               0.820    0.005575
best_on_calibration  0.614    0.028308
cells: 425, pooled over their held-out items, not the table above's means over seeds
members: anthropic/claude-sonnet-4 22, deepseek/deepseek-r1-0528 59, deepseek/deepseek-v3-0324 319, deepseek/deepseek-v3.1-terminus 307, google/gemini-2.5-flash 14, moonshotai/kimi-k2-0905 50, openai/gpt-5 50, openai/gpt-5-chat 25, qwen/qwen3-235b-a22b-2507 350, qwen/qwen3-235b-a22b-thinking-2507 29, z-ai/glm-4.6 50
real_panel: unavailable, race: unavailable

bar 0.2, cost_effective, panel oracle k=3
strategy             success  cost_per_item_usd
-------------------  -------  -----------------
panel_oracle         0.762    0.006372
routed               0.647    0.000475
oracle               0.894    0.002706
best_on_calibration  0.695    0.017971
cells: 346, pooled over their held-out items, not the table above's means over seeds
members: anthropic/claude-sonnet-4 2, deepseek/deepseek-r1-0528 8, deepseek/deepseek-v3-0324 309, deepseek/deepseek-v3.1-terminus 275, google/gemini-2.5-flash 14, google/gemini-2.5-pro 14, moonshotai/kimi-k2-0905 50, openai/gpt-5 19, openai/gpt-5-chat 25, qwen/qwen3-235b-a22b-2507 322
real_panel: unavailable, race: unavailable

bar 0.2, cost_blind, panel oracle k=3
strategy             success  cost_per_item_usd
-------------------  -------  -----------------
panel_oracle         0.762    0.006372
routed               0.695    0.018299
oracle               0.894    0.002706
best_on_calibration  0.695    0.017971
cells: 346, pooled over their held-out items, not the table above's means over seeds
members: anthropic/claude-sonnet-4 2, deepseek/deepseek-r1-0528 8, deepseek/deepseek-v3-0324 309, deepseek/deepseek-v3.1-terminus 275, google/gemini-2.5-flash 14, google/gemini-2.5-pro 14, moonshotai/kimi-k2-0905 50, openai/gpt-5 19, openai/gpt-5-chat 25, qwen/qwen3-235b-a22b-2507 322
real_panel: unavailable, race: unavailable

bar 0.3, cost_effective, panel oracle k=3
strategy             success  cost_per_item_usd
-------------------  -------  -----------------
panel_oracle         0.791    0.002906
routed               0.654    0.000416
oracle               0.899    0.002138
best_on_calibration  0.698    0.015906
cells: 325, pooled over their held-out items, not the table above's means over seeds
members: deepseek/deepseek-v3-0324 259, deepseek/deepseek-v3.1-terminus 273, internlm/intern-s1 1, moonshotai/kimi-k2-0905 1, openai/gpt-5-chat 75, qwen/qwen3-235b-a22b-2507 316, qwen/qwen3-235b-a22b-thinking-2507 50
real_panel: unavailable, race: unavailable

bar 0.3, cost_blind, panel oracle k=3
strategy             success  cost_per_item_usd
-------------------  -------  -----------------
panel_oracle         0.791    0.002906
routed               0.698    0.016240
oracle               0.899    0.002138
best_on_calibration  0.698    0.015906
cells: 325, pooled over their held-out items, not the table above's means over seeds
members: deepseek/deepseek-v3-0324 259, deepseek/deepseek-v3.1-terminus 273, internlm/intern-s1 1, moonshotai/kimi-k2-0905 1, openai/gpt-5-chat 75, qwen/qwen3-235b-a22b-2507 316, qwen/qwen3-235b-a22b-thinking-2507 50
real_panel: unavailable, race: unavailable

bar 0.4, cost_effective, panel oracle k=3
strategy             success  cost_per_item_usd
-------------------  -------  -----------------
panel_oracle         0.814    0.006928
routed               0.654    0.000416
oracle               0.899    0.002138
best_on_calibration  0.698    0.015906
cells: 325, pooled over their held-out items, not the table above's means over seeds
members: deepseek/deepseek-v3-0324 247, deepseek/deepseek-v3.1-terminus 263, google/gemini-2.5-pro 49, moonshotai/kimi-k2-0905 15, openai/gpt-5-chat 26, qwen/qwen3-235b-a22b-2507 325, qwen/qwen3-235b-a22b-thinking-2507 50
real_panel: unavailable, race: unavailable

bar 0.4, cost_blind, panel oracle k=3
strategy             success  cost_per_item_usd
-------------------  -------  -----------------
panel_oracle         0.814    0.006928
routed               0.698    0.016240
oracle               0.899    0.002138
best_on_calibration  0.698    0.015906
cells: 325, pooled over their held-out items, not the table above's means over seeds
members: deepseek/deepseek-v3-0324 247, deepseek/deepseek-v3.1-terminus 263, google/gemini-2.5-pro 49, moonshotai/kimi-k2-0905 15, openai/gpt-5-chat 26, qwen/qwen3-235b-a22b-2507 325, qwen/qwen3-235b-a22b-thinking-2507 50
real_panel: unavailable, race: unavailable

bar 0.5, cost_effective, panel oracle k=3
strategy             success  cost_per_item_usd
-------------------  -------  -----------------
panel_oracle         0.866    0.003540
routed               0.755    0.000751
oracle               0.946    0.003291
best_on_calibration  0.836    0.025750
cells: 275, pooled over their held-out items, not the table above's means over seeds
members: deepseek/deepseek-r1-0528 5, deepseek/deepseek-v3-0324 150, deepseek/deepseek-v3.1-terminus 217, google/gemini-2.5-flash 1, internlm/intern-s1 45, moonshotai/kimi-k2-0905 99, openai/gpt-5-chat 26, qwen/qwen3-235b-a22b-2507 243, qwen/qwen3-235b-a22b-thinking-2507 30, z-ai/glm-4.6 9
real_panel: unavailable, race: unavailable

bar 0.5, cost_blind, panel oracle k=3
strategy             success  cost_per_item_usd
-------------------  -------  -----------------
panel_oracle         0.866    0.003540
routed               0.836    0.026204
oracle               0.946    0.003291
best_on_calibration  0.836    0.025750
cells: 275, pooled over their held-out items, not the table above's means over seeds
members: deepseek/deepseek-r1-0528 5, deepseek/deepseek-v3-0324 150, deepseek/deepseek-v3.1-terminus 217, google/gemini-2.5-flash 1, internlm/intern-s1 45, moonshotai/kimi-k2-0905 99, openai/gpt-5-chat 26, qwen/qwen3-235b-a22b-2507 243, qwen/qwen3-235b-a22b-thinking-2507 30, z-ai/glm-4.6 9
real_panel: unavailable, race: unavailable

bar 0.6, cost_effective, panel oracle k=3
strategy             success  cost_per_item_usd
-------------------  -------  -----------------
panel_oracle         0.871    0.005072
routed               0.785    0.000821
oracle               0.942    0.003428
best_on_calibration  0.863    0.024533
cells: 220, pooled over their held-out items, not the table above's means over seeds
members: deepseek/deepseek-r1-0528 27, deepseek/deepseek-v3-0324 99, deepseek/deepseek-v3.1-terminus 179, google/gemini-2.5-flash 13, google/gemini-2.5-pro 5, internlm/intern-s1 13, moonshotai/kimi-k2-0905 91, openai/gpt-5 7, openai/gpt-5-chat 50, qwen/qwen3-235b-a22b-2507 127, qwen/qwen3-235b-a22b-thinking-2507 37, z-ai/glm-4.6 12
real_panel: unavailable, race: unavailable

bar 0.6, cost_blind, panel oracle k=3
strategy             success  cost_per_item_usd
-------------------  -------  -----------------
panel_oracle         0.871    0.005072
routed               0.863    0.024953
oracle               0.942    0.003428
best_on_calibration  0.863    0.024533
cells: 220, pooled over their held-out items, not the table above's means over seeds
members: deepseek/deepseek-r1-0528 27, deepseek/deepseek-v3-0324 99, deepseek/deepseek-v3.1-terminus 179, google/gemini-2.5-flash 13, google/gemini-2.5-pro 5, internlm/intern-s1 13, moonshotai/kimi-k2-0905 91, openai/gpt-5 7, openai/gpt-5-chat 50, qwen/qwen3-235b-a22b-2507 127, qwen/qwen3-235b-a22b-thinking-2507 37, z-ai/glm-4.6 12
real_panel: unavailable, race: unavailable

bar 0.7, cost_effective, panel oracle k=3
strategy             success  cost_per_item_usd
-------------------  -------  -----------------
panel_oracle         0.905    0.028133
routed               0.822    0.004257
oracle               0.943    0.003454
best_on_calibration  0.870    0.023756
cells: 156, pooled over their held-out items, not the table above's means over seeds
members: deepseek/deepseek-r1-0528 89, deepseek/deepseek-v3-0324 50, deepseek/deepseek-v3.1-terminus 61, google/gemini-2.5-pro 13, moonshotai/kimi-k2-0905 6, openai/gpt-5 87, openai/gpt-5-chat 4, qwen/qwen3-235b-a22b-2507 57, qwen/qwen3-235b-a22b-thinking-2507 97, z-ai/glm-4.6 4
real_panel: unavailable, race: unavailable

bar 0.7, cost_blind, panel oracle k=3
strategy             success  cost_per_item_usd
-------------------  -------  -----------------
panel_oracle         0.905    0.028133
routed               0.870    0.024081
oracle               0.943    0.003454
best_on_calibration  0.870    0.023756
cells: 156, pooled over their held-out items, not the table above's means over seeds
members: deepseek/deepseek-r1-0528 89, deepseek/deepseek-v3-0324 50, deepseek/deepseek-v3.1-terminus 61, google/gemini-2.5-pro 13, moonshotai/kimi-k2-0905 6, openai/gpt-5 87, openai/gpt-5-chat 4, qwen/qwen3-235b-a22b-2507 57, qwen/qwen3-235b-a22b-thinking-2507 97, z-ai/glm-4.6 4
real_panel: unavailable, race: unavailable

bar 0.8, cost_effective, panel oracle k=3
strategy             success  cost_per_item_usd
-------------------  -------  -----------------
panel_oracle         0.906    0.006926
routed               0.840    0.000561
oracle               0.950    0.000736
best_on_calibration  0.875    0.012093
cells: 51, pooled over their held-out items, not the table above's means over seeds
members: anthropic/claude-sonnet-4 22, deepseek/deepseek-r1-0528 8, deepseek/deepseek-v3.1-terminus 50, internlm/intern-s1 21, openai/gpt-5 1, openai/gpt-5-chat 2, qwen/qwen3-235b-a22b-2507 48, qwen/qwen3-235b-a22b-thinking-2507 1
real_panel: unavailable, race: unavailable

bar 0.8, cost_blind, panel oracle k=3
strategy             success  cost_per_item_usd
-------------------  -------  -----------------
panel_oracle         0.906    0.006926
routed               0.875    0.012093
oracle               0.950    0.000736
best_on_calibration  0.875    0.012093
cells: 51, pooled over their held-out items, not the table above's means over seeds
members: anthropic/claude-sonnet-4 22, deepseek/deepseek-r1-0528 8, deepseek/deepseek-v3.1-terminus 50, internlm/intern-s1 21, openai/gpt-5 1, openai/gpt-5-chat 2, qwen/qwen3-235b-a22b-2507 48, qwen/qwen3-235b-a22b-thinking-2507 1
real_panel: unavailable, race: unavailable
```

[panel.json](panel.json) holds the 16 rows these blocks print, and its `--table` line below prints them byte for byte; the `evidence` workflow reruns these commands on GitHub and fails if `panel.json` changes by a byte (`DESIGN.md` 12.13, v1.921). `tests/test_evidence_llmrouterbench_panel.py` checks their layout and every number above, and with `LLMROUTERBENCH_PANEL` set and the pinned file cached rebuilds the file byte for byte (`DESIGN.md` 12.4, v1.920). They come from:

```bash
python -m pip install -e .
python evidence/llmrouterbench/convert.py --out llmrouterbench-matrix.jsonl
model-routing evaluate --outcomes llmrouterbench-matrix.jsonl --bar 0.1 0.2 0.3 0.4 0.5 0.6 0.7 0.8 --seeds 50 --panel-oracle-k 3
python evidence/llmrouterbench/panel.py --matrix llmrouterbench-matrix.jsonl --out evidence/llmrouterbench/panel.json
python evidence/llmrouterbench/panel.py --table evidence/llmrouterbench/panel.json
```

## Under a request limit

[rate-limits.json](rate-limits.json) replays the held-out items of seed 0, 5,973 calls over the 9 tasks, through the library's executor with RouterBench's replay (`evidence/routerbench/rate_limits.py`, DESIGN 12.33), run here by `rate_limits.py` at the 8 bars of the table above (DESIGN 12.7): each task is routed on its calibration half as above, with up to 2 fallbacks, and the calls go in one shuffled order, one every 0.1 seconds on a fake clock, through one rate limiter with a 60-second window that every task shares. Every answer is accepted, so only the limiter moves a call down its route. The unlimited replay runs first; then every model's requests-per-minute limit (`rpm_limit`) is set to 100%, 50% and 25% of the most calls the unlimited replay sent it in any window, rounded down and at least 1. Each call's outcome and cost are the dataset's records, replayed in a shuffled order: the limiter is the library's, not throttling seen from a live provider.

`limit_share` is that share (`-` for the unlimited replay); `success` is the share of all calls answered right, a record scored 0.5 counted a miss as above and a call refused whole (every entry of its route refused) counted wrong at no cost; `success_range` is the lowest and highest `success` of the row over seeds 0 to 4; `answered_success` is the share right among the calls answered; `cost_usd` is the recorded cost of the answered calls; `moved_share` is the share answered by a fallback, `refused_share` the share refused whole and `refused_range` its lowest and highest over the same seeds. Every other column is seed 0's.

```text
$ python evidence/llmrouterbench/rate_limits.py --table evidence/llmrouterbench/rate-limits.json
bar  flavor          limit_share  success  success_range  answered_success  cost_usd  moved_share  refused_share  refused_range
---  --------------  -----------  -------  -------------  ----------------  --------  -----------  -------------  -------------
0.1  cost_effective  -            0.542    0.542..0.556   0.542             39.7977   0.000        0.000          0.000..0.000
0.1  cost_effective  1.0          0.542    0.542..0.556   0.542             39.7977   0.000        0.000          0.000..0.000
0.1  cost_effective  0.5          0.380    0.370..0.383   0.451             49.7063   0.342        0.158          0.158..0.174
0.1  cost_effective  0.25         0.260    0.251..0.264   0.365             56.0380   0.464        0.288          0.288..0.302
0.1  cost_blind      -            0.605    0.605..0.617   0.605             172.1430  0.000        0.000          0.000..0.000
0.1  cost_blind      1.0          0.605    0.605..0.617   0.605             172.1430  0.000        0.000          0.000..0.000
0.1  cost_blind      0.5          0.477    0.477..0.588   0.590             108.2172  0.301        0.192          0.000..0.192
0.1  cost_blind      0.25         0.390    0.390..0.566   0.584             63.3105   0.418        0.332          0.000..0.332
0.2  cost_effective  -            0.571    0.567..0.582   0.571             95.9019   0.000        0.000          0.000..0.000
0.2  cost_effective  1.0          0.571    0.567..0.582   0.571             95.9019   0.000        0.000          0.000..0.000
0.2  cost_effective  0.5          0.401    0.378..0.401   0.476             133.1010  0.337        0.158          0.158..0.250
0.2  cost_effective  0.25         0.282    0.247..0.282   0.396             159.1416  0.464        0.287          0.287..0.427
0.2  cost_blind      -            0.605    0.605..0.617   0.605             172.1430  0.000        0.000          0.000..0.000
0.2  cost_blind      1.0          0.605    0.605..0.617   0.605             172.1430  0.000        0.000          0.000..0.000
0.2  cost_blind      0.5          0.477    0.477..0.578   0.595             107.2233  0.292        0.197          0.074..0.197
0.2  cost_blind      0.25         0.391    0.391..0.547   0.587             62.6905   0.413        0.335          0.147..0.335
0.3  cost_effective  -            0.571    0.571..0.582   0.571             95.9019   0.000        0.000          0.000..0.000
0.3  cost_effective  1.0          0.571    0.571..0.582   0.571             95.9019   0.000        0.000          0.000..0.000
0.3  cost_effective  0.5          0.417    0.417..0.435   0.504             115.4741  0.322        0.173          0.162..0.173
0.3  cost_effective  0.25         0.301    0.301..0.328   0.437             131.9360  0.441        0.310          0.290..0.310
0.3  cost_blind      -            0.605    0.605..0.617   0.605             172.1430  0.000        0.000          0.000..0.000
0.3  cost_blind      1.0          0.605    0.605..0.617   0.605             172.1430  0.000        0.000          0.000..0.000
0.3  cost_blind      0.5          0.477    0.477..0.584   0.594             106.3494  0.292        0.197          0.014..0.197
0.3  cost_blind      0.25         0.390    0.390..0.562   0.586             62.4407   0.413        0.335          0.024..0.335
0.4  cost_effective  -            0.571    0.571..0.582   0.571             95.9019   0.000        0.000          0.000..0.000
0.4  cost_effective  1.0          0.571    0.571..0.582   0.571             95.9019   0.000        0.000          0.000..0.000
0.4  cost_effective  0.5          0.444    0.430..0.444   0.536             127.9033  0.326        0.173          0.173..0.187
0.4  cost_effective  0.25         0.339    0.321..0.339   0.492             148.2682  0.443        0.310          0.310..0.325
0.4  cost_blind      -            0.605    0.605..0.617   0.605             172.1430  0.000        0.000          0.000..0.000
0.4  cost_blind      1.0          0.605    0.605..0.617   0.605             172.1430  0.000        0.000          0.000..0.000
0.4  cost_blind      0.5          0.477    0.477..0.582   0.594             106.3494  0.292        0.197          0.015..0.197
0.4  cost_blind      0.25         0.390    0.390..0.561   0.586             62.4407   0.413        0.335          0.025..0.335
0.5  cost_effective  -            0.574    0.574..0.582   0.574             95.9787   0.000        0.000          0.000..0.000
0.5  cost_effective  1.0          0.574    0.574..0.582   0.574             95.9787   0.000        0.000          0.000..0.000
0.5  cost_effective  0.5          0.478    0.478..0.572   0.541             144.1686  0.373        0.116          0.000..0.124
0.5  cost_effective  0.25         0.388    0.388..0.564   0.502             175.4321  0.520        0.227          0.000..0.230
0.5  cost_blind      -            0.605    0.605..0.617   0.605             172.1430  0.000        0.000          0.000..0.000
0.5  cost_blind      1.0          0.605    0.605..0.617   0.605             172.1430  0.000        0.000          0.000..0.000
0.5  cost_blind      0.5          0.404    0.404..0.588   0.617             105.6922  0.149        0.345          0.010..0.345
0.5  cost_blind      0.25         0.268    0.268..0.564   0.650             59.1338   0.162        0.588          0.029..0.588
0.6  cost_effective  -            0.577    0.577..0.584   0.577             99.5693   0.000        0.000          0.000..0.000
0.6  cost_effective  1.0          0.577    0.577..0.584   0.577             99.5693   0.000        0.000          0.000..0.000
0.6  cost_effective  0.5          0.569    0.468..0.572   0.569             152.7689  0.443        0.000          0.000..0.170
0.6  cost_effective  0.25         0.562    0.385..0.562   0.562             188.5409  0.722        0.000          0.000..0.312
0.6  cost_blind      -            0.605    0.605..0.617   0.605             172.1430  0.000        0.000          0.000..0.000
0.6  cost_blind      1.0          0.605    0.605..0.617   0.605             172.1430  0.000        0.000          0.000..0.000
0.6  cost_blind      0.5          0.477    0.477..0.588   0.590             108.2172  0.301        0.192          0.000..0.192
0.6  cost_blind      0.25         0.390    0.390..0.566   0.584             63.3105   0.418        0.332          0.000..0.332
0.7  cost_effective  -            0.591    0.591..0.598   0.591             123.0128  0.000        0.000          0.000..0.000
0.7  cost_effective  1.0          0.591    0.591..0.598   0.591             123.0128  0.000        0.000          0.000..0.000
0.7  cost_effective  0.5          0.440    0.440..0.530   0.612             78.1122   0.230        0.281          0.118..0.281
0.7  cost_effective  0.25         0.334    0.334..0.461   0.653             37.9281   0.275        0.489          0.238..0.489
0.7  cost_blind      -            0.605    0.605..0.617   0.605             172.1430  0.000        0.000          0.000..0.000
0.7  cost_blind      1.0          0.605    0.605..0.617   0.605             172.1430  0.000        0.000          0.000..0.000
0.7  cost_blind      0.5          0.477    0.477..0.588   0.590             108.2172  0.301        0.192          0.000..0.192
0.7  cost_blind      0.25         0.390    0.390..0.566   0.584             63.3105   0.418        0.332          0.000..0.332
0.8  cost_effective  -            0.600    0.600..0.606   0.600             145.6427  0.000        0.000          0.000..0.000
0.8  cost_effective  1.0          0.600    0.600..0.606   0.600             145.6427  0.000        0.000          0.000..0.000
0.8  cost_effective  0.5          0.442    0.438..0.546   0.624             97.5393   0.189        0.291          0.053..0.291
0.8  cost_effective  0.25         0.340    0.334..0.502   0.671             56.2269   0.252        0.493          0.086..0.493
0.8  cost_blind      -            0.605    0.605..0.617   0.605             172.1430  0.000        0.000          0.000..0.000
0.8  cost_blind      1.0          0.605    0.605..0.617   0.605             172.1430  0.000        0.000          0.000..0.000
0.8  cost_blind      0.5          0.447    0.447..0.549   0.581             104.4540  0.262        0.231          0.047..0.231
0.8  cost_blind      0.25         0.342    0.342..0.504   0.563             58.1842   0.356        0.394          0.077..0.394
```

- The 100% rows are the unlimited ones: a limit at each model's peak moves no call, and the script raises an error if one does. The unlimited rows are `evaluate`'s routed success and cost at seed 0, so they differ from the 50-seed means above (`cost_blind` 0.605 here, 0.615 there)
- At seed 0 the `aime` calibration half holds 29 of its 60 items, under `min_samples` 30, so no model clears `aime` at any bar and the router takes the best model available on that half (`on_no_model` `best_available`, DESIGN 12.3); a seeded sha256 of each item's ID picks its half (DESIGN 12.2), so a half of 60 need not hold 30, and at seeds 1 to 4 it holds 22, 25, 30 and 28 items: only seed 3's reaches `min_samples`
- How much a limit refuses: at 50% of each peak, 0.0% to 34.5% of the calls are refused whole at seed 0 over the 16 rows here, against 6.2% to 33.7% over RouterBench's 8; at 25%, 0.0% to 58.8% here, against 9.2% to 57.0%. The lowest `success` at 25% at seed 0 is 0.260 here (bar 0.1 `cost_effective`, 28.8% refused whole), against 0.316 there (bar 0.7 `cost_effective`)
- Where the refused calls move: a call whose first entry is refused goes to the next entry of its route, and one refused at every entry is refused whole. At 50%, at seed 0, a fallback answers 14.9% to 44.3% of the calls here, against 22.7% to 43.0% on RouterBench, and at 25% 16.2% to 72.2%, against 21.8% to 65.0%. A model the unlimited replay never called gets no limit and takes every call moved to it: seed 0's `cost_blind` limits name 4 of the 13 models here (`openai/gpt-5`, peak 360 of the 600 calls a 60-second window holds, `qwen/qwen3-235b-a22b-2507` 235, `google/gemini-2.5-pro` 65 and `deepseek/deepseek-r1-0528` 12), against 3 of 11 on RouterBench, whose largest peak, 597, is nearly all of a window
- Bar 0.6 `cost_effective` refuses no call whole at 50% or 25% at seed 0 (the file records each model's limit, not each route, so it does not show why); a fallback answers 44.3% and 72.2% of the calls, and `success` is 0.569 and 0.562 against 0.577 unlimited; over the seeds those rows reach 0.468 and 0.385, with up to 17.0% and 31.2% refused whole
- `success` is a floor, since a caller would queue or retry a refused call; over the answered calls alone the lowest at seed 0 is 0.365 (bar 0.1 `cost_effective` at 25%, 0.542 unlimited), against RouterBench's 0.685
- Over the 5 seeds 0 to 4, each with its own split, order and limits (5,945 to 6,027 held-out calls), the widest `success` range of any row is 0.296 (bar 0.5 `cost_blind` at 25%); seed 0's `success` is the lowest of its range, and its `refused_share` the highest, in 20 of the 32 limited rows, every `cost_blind` one among them, while on RouterBench seed 0's `success` is the highest of its range, and its `refused_share` the lowest, in 12 of its 16, so read each seed-0 number with its range

Regenerate (the `evidence` workflow reruns these commands on GitHub and fails if `rate-limits.json` changes by a byte, `DESIGN.md` 12.13, v1.861; with the pinned file cached and `LLMROUTERBENCH_RATE_LIMITS` set, a test regenerates it byte for byte, 12.7, v1.857):

```bash
python -m pip install -e .
python evidence/llmrouterbench/convert.py --out llmrouterbench-matrix.jsonl
python evidence/llmrouterbench/rate_limits.py --matrix llmrouterbench-matrix.jsonl --out evidence/llmrouterbench/rate-limits.json
python evidence/llmrouterbench/rate_limits.py --table evidence/llmrouterbench/rate-limits.json
```
