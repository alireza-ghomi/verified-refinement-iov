# Step 1 summary: the code of the authors of arXiv:2605.04436 and the comparison before and after the LLM

## Main result

- **The comparison is possible**, but not with `simulation_data_N.json`. The correct pair is
  `simulation_data_cvx_drl_resource_N.json` (before) and `simulation_data_optimized_N.json` (after), both in
  `simulated_data/simulated_data1 - 副本/`. For each load there are 20 frames, 100 frames in total.
- **In most frames the LLM did not improve the objective.** Of 100 frames, with the formula of the authors' plotting code 40 frames became better, 11 unchanged and 49 worse.
  With the paper's weights these numbers are 38, 11 and 51.
- **The number of failed tasks increased, not decreased:** the mean per frame went from 4.11 to 4.50.
- **The value recorded in the `optimized` file shows this result reversed** (4.11 to 3.36), because
  `LLM_Optimization_Loop.py:774` rounds the delay of the "after" side to one decimal while the "before" side is not rounded.
  This way a delay of 1.04 s is recorded as 1.0 and counted as successful. 114 of the 450 failures of the "after" side are hidden this way.

## Result per load

Percentage of frames as **better / unchanged / worse**. Both sides were recomputed with one single pipeline and without rounding.

| Load (Mb) | J of Fig. 10 (`绘图.py`) | J of the paper (ω₃=5) | Number of failed |
|---|---|---|---|
| 30 | 35 / 10 / 55 | 35 / 10 / 55 | 10 / 70 / 20 |
| 35 | 40 / 5 / 55 | 35 / 5 / 60 | 5 / 40 / 55 |
| 40 | 45 / 5 / 50 | 45 / 5 / 50 | 25 / 20 / 55 |
| 45 | 55 / 5 / 40 | 55 / 5 / 40 | 30 / 30 / 40 |
| 50 | 25 / 30 / 45 | 20 / 30 / 50 | 5 / 60 / 35 |
| **All** | **40 / 11 / 49** | **38 / 11 / 51** | **15 / 44 / 41** |

Mean per frame:

| Load | J of Fig. 10 | J of the paper | Failed | Total delay (s) | Energy (J) | Total deadline violation (s) |
|---|---|---|---|---|---|---|
| 30 | 24.96 → 24.16 | 20.80 → 20.74 | 1.10 → 1.15 | 19.27 → 19.46 | 1043.2 → 1046.8 | 0.097 → 0.048 |
| 35 | 31.97 → 31.28 | 25.63 → 25.74 | 2.15 → 2.85 | 23.32 → 23.68 | 1123.2 → 1127.1 | 0.237 → 0.185 |
| 40 | 42.82 → 38.44 | 32.07 → 31.05 | 3.20 → 3.70 | 28.19 → 28.29 | 1180.5 → 1186.8 | 0.540 → 0.316 |
| 45 | 61.19 → 58.49 | 41.45 → 40.69 | 5.65 → 5.85 | 34.51 → 34.39 | 1220.7 → 1229.2 | 1.143 → 1.014 |
| 50 | 103.95 → 104.82 | 58.25 → 58.72 | 8.45 → 8.95 | 42.68 → 43.02 | 1246.7 → 1247.3 | 2.864 → 2.891 |
| **All** | **52.98 → 51.44** | **35.64 → 35.39** | **4.11 → 4.50** | **29.60 → 29.77** | **1162.9 → 1167.5** | **0.976 → 0.891** |

In each cell, the first number is the value before and the second the value after the LLM.

### Reading of these numbers

- **The mean J is slightly better, but the median is not.** The mean improvement is 2.9% in the J of Fig. 10 and 0.7% in the J of the paper, and it comes from a few frames with a large improvement
  (best −21 at load 40, worst +10 at load 50). The median ΔJ is 0 for Fig. 10 and +0.06 for the paper.
- **The change in J is not statistically significant.** The sign test on the changed frames gives p=0.40 (Fig. 10) and p=0.20 (paper).
  For the increase in failures p≈0.0007. This test assumes the frames are independent, whereas the frames of one run are correlated, so the real p is larger.
- **The LLM shortens the delay tail, but pushes a few other vehicles past the deadline.** The mean largest delay went from 1.33 to 1.26 s and the total violation from 0.976 to 0.891, but the number of failures went up.
- **The LP objective improves, but the real result does not.** The LP objective improved in 85% of frames and got worse in 4%. A likely reason is that the LP computes with the fixed queue Qi/Qu,
  whereas the evaluator simulates the FIFO queue. This explanation has not yet been tested.
- **The "unchanged" frames are exactly the 11 frames in which the LLM did nothing.** All 89 frames in which the LLM took an action changed J.
  With a 0.1% threshold for "unchanged", the J of Fig. 10 over all frames becomes 39 / 12 / 49, so the result is not sensitive to the threshold.
- **With ω₂=0.02** (the second value of Table I of the paper) and ω₃=5: better 34, unchanged 11, worse 55 frames.

### Effect of rounding

| Load | Failed, recorded value (before raw, after rounded) | Both rounded | Both raw (correct) | Hidden failures |
|---|---|---|---|---|
| 30 | 1.10 → 0.35 | 0.40 → 0.35 | 1.10 → 1.15 | 16 |
| 35 | 2.15 → 2.00 | 1.70 → 2.00 | 2.15 → 2.85 | 17 |
| 40 | 3.20 → 2.45 | 2.35 → 2.45 | 3.20 → 3.70 | 25 |
| 45 | 5.65 → 4.75 | 4.70 → 4.75 | 5.65 → 5.85 | 22 |
| 50 | 8.45 → 7.25 | 6.95 → 7.25 | 8.45 → 8.95 | 34 |
| **All** | **4.11 → 3.36** | **3.22 → 3.36** | **4.11 → 4.50** | **114** |

If the recorded values themselves are compared without checking, this is what is seen over all frames:

- Number of failed: 59 frames better, 35 unchanged and 6 worse (versus 15, 44 and 41 in the correct case).
- J of Fig. 10: 54 frames better and 46 worse.

The success rate with the authors' definition (divided by 50 vehicles) is:

- Before the LLM: 91.78%
- After the LLM, according to the recorded value: 93.28%
- After the LLM, real value: 91.00%

`绘图.py` in the original zip reads these same files with the condition `delay <= 1`. So the paper's claim about the improvement of the success rate (Fig. 9) may come from this rounding.
This **has not been proven**: it is not known whether the printed figure was made from exactly this version of the data.

## Validity of the comparison

| Check | Result |
|---|---|
| Identical frame state (load, positions, association, channel, Qi/Qu) | 100 of 100 frames |
| Reproduction of the recorded "before" values with the authors' pipeline | delay error 0, energy error below 1e-7, J error below 1e-10 |
| Reproduction of the recorded "after" values (after the same rounding) | delay, energy, rates and LP objective without error |
| Sensitivity of the reproduction test | yes: the delays of the two allocations differ by up to 1.1 s |
| Result for the 100 frames with the logic of `identify_issues` | all RB receivers are from failed and all donors from rich; no action in a non-eligible frame |
| 15 prompts of `llm_prompts/` versus the baseline frames | all 15 prompts are identical in the failed and rich sets and in the delay values |
| Validity of the allocation after the LLM | no duplicate RB, no RB on an uncovered link, no emptied source link, no loaded vehicle with zero rate |
| Rerun | byte-for-byte identical output |
| The authors' code not changed | 972 files before and after the work: 0 changed, 0 removed, 0 added |

The modules that the evaluator uses (`LLM_Optimization_Loop.py`, `TaskAllocation.py`, `test_channal.py`, `llm_optimizer_prompt.py`) are identical to the original zip. No LLM or API was called in this step.

### Definitions

- **Pipeline** (the same as `LLM_Optimization_Loop.main`, lines 679 to 768): rate from the allocation and power, then the LP, then `calculate_real_delay_energy`.
  Both sides take this same path and only the allocation and power differ.
- **Failed:** raw delay greater than 1 s (the same condition `delay <= 1` in `绘图.py:97` for success).
- **J of Fig. 10** (`绘图.py:247,297`): `D + 0.001·E + 20·Σ(T-1)⁺ + 0.001·E_flight`.
- **J of the paper** (Table I, Eq. 36a): `D + 0.001·E + 5·Σ(T-1)⁺`.
- **Unchanged:** |ΔJ| below 1e-6.

### Limitations

- **One run per load:** there is only one realization with 20 correlated frames and the LLM was run with `temperature=0.7`. The numbers describe this one run, not the distribution of the LLM's behaviour.
- **The raw LLM output was not saved:** `llm_outputs/` has only `uav_positions` and the actions, the response text and the reasons are not available. The actions are seen only from the difference of the two files.
- **The source of each frame cannot be determined:** it cannot be proven whether each frame really came from Qwen or from `fallback_optimizer`. The pattern of 5 frames is consistent with fallback, and in 7 eligible frames no action was taken (empty response, parse error or something else).
- **Queue assumption:** Algorithm 1 of the paper updates the queue after the first LP, but the code uses the logged Qi/Qu. This comparison follows the code.

## What each result file stores

The path `副本` means `simulated_data/simulated_data1 - 副本/`. Each file is a list of 20 frames.

| File | Content | Allocation and channel | Same frames as `cvx_drl_resource`? |
|---|---|---|---|
| `副本/simulation_data_cvx_drl_resource_N` | output of `main.py` with CVX+DRL+LP, without LLM; the input of the LLM loop; V2I and V2U have the same power | yes, with Qi/Qu | reference |
| `副本/simulation_data_optimized_N` | output of `LLM_Optimization_Loop.main`: allocation and power after the LLM, LP again, **delay and `total_delay` rounded**, plus `total_delay_optimized`, whose name is misleading and which is in fact the LP objective | yes | **yes, 20 of 20** |
| `simulation_data_N` | 15 keys; **fixed power 23/15 dBm**, i.e. with a non-DRL logic, not CVX+DRL+LP | no | **no, 0 of 20** |
| `simulation_data_with_LAM_N` | an older version with an LLM that sets power and allocation directly | no | no, 0 of 20 (not with `simulation_data_N` either) |
| `simulated_data_llm_first/…_N` | llm_first mode: fixed LP ratios with new rates | yes, plus `lp_gamma_*` | no, 0 of 20 (its baseline is not in the repository) |
| `副本/simulation_data_optimized.json` | older version of load 50 without Qi/Qu | has allocation | no |
| `optimization_results_*` | one LP decision for Figs. 11 and 12: `overall_objective_value` and per-vehicle details | no | not relevant |
| `MADQN`, `MADRL`, `maddpg`, `lvm`, `cvx2`, `height50` | baseline methods and the fixed-height scenario | usually no; some also lack `power_matrix` | not used in this comparison |

- **`simulation_data_N`:** identical in `simulated_data/` and `副本`. In `simulated_data1/` it has another version for loads 30 and 50.
- **`llm_prompts/`:** 15 prompts (the first 3 frames of each load) plus `decision_sample.json`, which holds the few-shot examples.
- **Results of `simulated_data1/`:** `cvx_drl_resource` and `optimized` do not exist there.

## Structure of the authors' code

| Part | Location | Note |
|---|---|---|
| Simulator | `main.py` (`ChannelManager.run_simulation`), `test_channal.py` | 50 vehicles, 5 UAVs, 55 RBs × 2 time slots = 110 RBs; 20 frames |
| UAV trajectory | `test_convex.py` (`DroneCoverageOptimizer`) | CVX |
| DDPG | `Resource_DRL.py`, `Train_Resource_DRL.py` | action of each vehicle (power, priority); random RB selection; model `models_drl_resource/drl_agent_4000.pth` |
| LLM part | `llm_optimizer_prompt.py`, `LLM_Optimization_Loop.py` | Chinese prompt and JSON; `transfer_rb` and `update_power`; model `qwen3-235b-a22b` |
| LP | `TaskAllocation.py` | `scipy.linprog` with HiGHS; variables T, ratios and x |
| Evaluator | `calculate_real_delay_energy` and `calculate_delay_and_energy` (`main.py:1328`) | real FIFO queue; on these data both give the same result |
| Objective | `绘图.py:247,297` and the LP objective | in the code there is no single function for J per frame |

### Important inconsistencies

1. **The penalty weight has three values:** the paper ω₃=5, the LP equivalent to 5 with `T ≤ 0.9 + 0.2x` (deadline 0.9, not 1), and Fig. 10 a coefficient of 20 (`1/w3` with `w3=0.05`).
2. **There is no verification:** the LLM loop has no step to check the result and reject a worse action. The paper mentions "deterministic constraint-checking", but `apply_actions` only keeps at least 1 RB and bounds the power.
3. **Contradiction with `README_REPRODUCE.md`:** this file says that `optimized` and `cvx_drl_resource` are not in the repository, whereas they are (in `副本`).
   This file and the current `绘图.py` map Proposed to `with_LAM_N` and DRL-Resource to `simulation_data_N`. These two do not share frames and the second is not DRL.
   So **Figs. 7 to 10 in `paper_figures/` do not show the comparison of the paper's methods.**
4. **The available version is not the same as the original zip:** relative to `New folder (10)/…-master.zip`, two `.py` files (`绘图.py`, `plot_trajectory_static.py`) and 18 PNGs differ and 14 files are extra (`README_REPRODUCE.md`, `run_all_figures.py`, figures). These changes were there beforehand.
5. **API key in the code:** `LLM_Optimization_Loop.py:291` and `LAM_class.py` contain a hard-coded `sk-…` key. It was not used and is not reproduced in this report. When running, a personal API key must be set, otherwise the program uses the key written in the code.
6. **`training_log.json`** goes only up to step 600 and the reward does not grow in it (−116.7 to −122.2). The model used is from step 4000, so no conclusion about it can be drawn from this log.

## Virtual environment

Path: `analysis/.venv` (Python 3.11.9), full list in `requirements_step1_freeze.txt`. The authors did not provide a requirements file and the list was derived from the imports.

| Status | Packages |
|---|---|
| Installed | numpy 2.4.6, scipy 1.17.1, matplotlib 3.11.1, pillow 12.3.0, cvxpy 1.9.2, tqdm 4.67.3, openai 2.20.0 |
| **Not installed** | **torch** and **flask** |

- **Cause:** `files.pythonhosted.org` does not resolve on this system and `download.pytorch.org` returns 403. The installed packages came from the local pip and uv cache.
- **Effect:** the computations of this report do not need them. But `main.py`, `Resource_DRL.py`, `Train_Resource_DRL.py` and the other files that depend on torch cannot be imported in this environment, so the simulator and DDPG were not run. flask is used only in `UAV_motivated_MADRL.py`.
- **Fix:** once the network works, run this from inside the `analysis` folder:

```bash
.venv/Scripts/python -m pip install torch flask
```

## Decisions taken

- **Work location:** the temporary working folder (`uav-drl`) contained neither of the two projects. The projects were in `Desktop/uav-project`, so `analysis` was created there, next to `paper_code`, and `uav-drl` was not touched.
- **`uavmec`:** exists only as `uavmec_verifier_llm.zip`. Its README was read from inside the zip and it was not unpacked, because this step did not need it.

## Files in this folder

| File | Task |
|---|---|
| `step1_compare.py` | main comparison |
| `step1_results.json`, `step1_per_frame.csv` | summary of results and per-frame data |
| `step1_inventory.py`, `step1_inventory.json` | check of the files and whether they share frames |
| `step1_provenance.py`, `step1_provenance.json` | check of the origin of `optimized` and of the prompts |
| `manifest_authors.py`, `authors_manifest_before.json` | hash list of the authors' code |
| `requirements_step1_freeze.txt` | package versions |

Rerun from inside `analysis`:

```bash
PYTHONIOENCODING=utf-8 PYTHONDONTWRITEBYTECODE=1 MPLBACKEND=Agg .venv/Scripts/python step1_compare.py
```
