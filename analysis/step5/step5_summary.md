# Step 5 summary: real-time budget, energy cap, distance to the best, and the final numbers of the paper

The registered plan is in `step5_plan.md`. Setting: LS decision. **All success numbers are on the independent K=20000 evaluator**, unless another evaluator is stated. Differences below 0.2 pp are noise. The authors' code did not change: the hashes of 972 files were checked at the end. No LLM or API was called.

## Main table

Times were measured in a single process. CPU: Intel Core i7-4702MQ at 2.2 GHz. Python 3.11.9, NumPy 2.4.6, SciPy 1.17.1, HiGHS 1.15.1. "Authors" means the 100 published frames and "simulator" means 10 seeds × 5 loads × 20 slots.

| Method | Authors: success % | Delay | J | Energy | Median / 95th percentile time s | Simulator: success % | Delay | J | Energy | Median / 95th percentile time s |
|---|---|---|---|---|---|---|---|---|---|---|
| O0 (=M0) | 90.65 | 29.61 | 35.70 | 1163 | 0.012 / 0.014 | 80.24 | 28.18 | 42.56 | 1167 | 0.011 / 0.014 |
| O3_B25 | 92.88 | 28.24 | 32.38 | 1178 | 0.067 / 0.080 | 85.33 | 26.35 | 35.50 | 1224 | 0.066 / 0.081 |
| O3_B200 | 94.52 | 27.05 | 30.41 | 1213 | 0.132 / 0.148 | — | — | — | — | — |
| M5O3e_B10_off200 | 94.81 | 27.10 | 30.26 | 1210 | 0.321 / 0.357 | — | — | — | — | — |
| M5O3e_B30_off200 | 94.80 | 27.12 | 30.17 | 1208 | 0.393 / 0.685 | — | — | — | — | — |
| M5O3_B30 (full) | 95.95 | 27.07 | 29.92 | 1206 | 3.635 / 4.227 | — | — | — | — | — |
| M5O3_B30 @ 1 s | 95.44 | — | — | — | ≤ 1.00 / ≤ 1.00 | 90.30 | 24.04 | 30.08 | 1316 | 1.000 / 1.000 |
| O3 with energy cap ε=0 | 93.46 | 28.65 | 34.00 | 1145 | — | 81.95 | 27.86 | 41.86 | 1163 | 0.132 / 0.158 |

## Part 0: audit

- **Number of frames:** 20 frames per load, i.e. 100 frames in total, not 100 frames per load. Steps 2 to 5 used exactly these 100 frames (`simulation_data_cvx_drl_resource_{30..50}.json` and `simulation_data_optimized_{30..50}.json`).
- **ω3:**
  - **ω3 = 5:** in the paper text (Table I and Eq. 36a) and in the simulator (`uavmec/config.py:62`, `w_penalty = 5.0`).
  - **ω3 = 20:** in the authors' plotting script, `绘图.py:247` (`w3 = 0.05`) and `绘图.py:299` (`(1/w3) * delay_violation`).
  - **w3 = 0.2 in `TaskAllocation.py:35`** is something else: the coefficient of the LP's auxiliary variable in the constraint `T ≤ 0.9 + 0.2x`.
  - The main analysis keeps ω3 = 5. The ω3 = 20 sensitivity is in `paper_tables.md`.
- **Part D was dropped:** there is no key (`DASHSCOPE_API_KEY` was not defined). No network call was made.

## Reproduction of the references (E_erg, must be below 0.1 pp)

| Method | Step 4 | Step 5 | Difference | Pass |
|---|---|---|---|---|
| O0 | 90.74 | 90.74 | -0.000 | yes |
| O3_B200 | 94.65 | 94.63 | -0.023 | yes |
| M5O3_B30 | 96.17 | 96.15 | -0.016 | yes |
| M5_B30 | 92.79 | 92.79 | +0.000 | yes |

The warm LP did not fall back to the cold solve in any frame (0 times).

## Hypothesis verdicts (Holm within each family)

| Hypothesis | Difference (pp, independent) | 95% CI | Holm | Verdict (independent) | Verdict (E_erg) |
|---|---|---|---|---|---|
| H-5A1: O3_B25 keeps ≥80% of the gain of O3_B200 | -0.86 | [-1.06, -0.66] | 1.0000 | rejected | rejected |
| H-5A2: M5O3@1s > O3@1s | +0.92 | [+0.71, +1.15] | <0.0001 | confirmed | confirmed |
| H-5A3: M5O3@1s − O0 ≥ 0.5 | +4.79 | [+4.38, +5.21] | <0.0001 | confirmed | confirmed |
| H-5B1: O3 with ε=0 > O0 | +2.82 | [+2.29, +3.34] | <0.0001 | confirmed | — |

- **H-5A1:** B* = 25, i.e. the smallest B_off with 95th percentile ≤ 1 s. All O3 budgets are below 0.2 s. The ratio gain(B*)/gain(B=200) = 0.58 with CI [0.50, 0.66], so it is below 80%. **Rejected.** The smallest budget is too small; B=200 also fits in real time (95th percentile 0.148 s).
- **H-5A2 and H-5A3:** within the 1-s deadline, M5O3_B30 is better than O3 and than O0.
- **H-5B1:** the share of the uncapped gain that remains with ε=0 is 0.73, with CI [0.63, 0.84]. That is, the energy cap does not remove the gain: O3 gains even while reducing energy. The share of “BS/UAV redistribution” (O3-noLocal) is 1.10, with CI [1.00, 1.20]. So almost all of the gain comes from moving load between the BS and the UAVs, not from returning work to local computation.

## Anytime curve (success %, independent)

| Deadline T (s) | O3 (B_off=200) | M5O3_B30 |
|---|---|---|
| 0.1 | 94.14 | 94.07 |
| 0.25 | 94.52 | 94.80 |
| 0.5 | 94.52 | 94.94 |
| 1.0 | 94.52 | 95.44 |
| 2.0 | 94.52 | 95.71 |

In every frame it was asserted that the returned state is never worse than O0. Figure: `figures/fig1_anytime.png`.

## Part B: energy cap (mean of 100 frames, independent)

| Method | Success % | Energy | Delay | J | Fraction local / BS / UAV |
|---|---|---|---|---|---|
| M5O3_B30_eps0.0 | 95.13 | 1143 | 28.52 | 33.17 | 0.353 / 0.201 / 0.445 |
| M5O3_B30_eps0.05 | 95.53 | 1179 | 27.62 | 31.20 | 0.340 / 0.209 / 0.451 |
| O0 | 90.65 | 1163 | 29.61 | 35.68 | 0.355 / 0.209 / 0.436 |
| O3_eps0.0 | 93.46 | 1145 | 28.65 | 34.00 | 0.354 / 0.201 / 0.445 |
| O3_eps0.05 | 94.01 | 1182 | 27.68 | 31.82 | 0.340 / 0.211 / 0.449 |
| O3_epsinf | 94.52 | 1213 | 27.05 | 30.41 | 0.330 / 0.220 / 0.450 |
| O3_noLocal | 94.89 | 1181 | 27.62 | 32.24 | 0.345 / 0.213 / 0.442 |

## Part C: distance to the best known and the queue-free bound (50 even frames, E_erg, failures per frame)

| Quantity | Mean | % frames with zero | Max |
|---|---|---|---|
| gap_o3_best | 0.96 | 46 | 6 |
| gap_o3_bound | 2.06 | 26 | 8 |
| gap_best_bound | 1.10 | 48 | 5 |
| gap_m5o3_joint | 0.42 | 70 | 3 |
| gap_m5o3_bound | 1.50 | 34 | 7 |
| gap_o0_bound | 3.70 | 4 | 12 |
| o0_failed | 4.02 | 2 | 14 |
| o3_failed | 2.38 | 18 | 10 |
| best_p2_failed | 1.42 | 38 | 5 |
| bound_m0_alloc | 0.32 | 74 | 2 |
| m5o3_failed | 1.68 | 30 | 9 |
| best_joint_failed | 1.26 | 34 | 7 |

"Best known" is not a proven optimum. Only the queue-free bound is a bound: queue and capacity are removed, so no method fails less than it with that allocation. Figure: `figures/fig5_gaps.png`.

## Part E: replication on the simulator (unit = seed, CI with t over 10 seeds)

| Method versus O0 | Difference (pp) | 95% CI | Holm | Sign on the authors' frames | Verdict |
|---|---|---|---|---|---|
| M5O3_B30@1s | +10.06 | [+9.58, +10.54] | 0.0029 | +4.79 | replicated |
| O3_B25 | +5.09 | [+4.78, +5.40] | 0.0029 | +2.24 | replicated |
| O3_eps0 | +1.70 | [+1.52, +1.89] | 0.0029 | +2.82 | replicated |

## Part F

- **`paper_numbers.json` and `paper_tables.md`:** 38 numbers, all recomputed from the stored per-frame data. Numbers that differ from earlier reports by more than 0.1 pp: 0.
- **ω3=20 sensitivity:** in `paper_tables.md`. Success does not change; only J and perhaps the ranking change.
- **Figures** (`figures/`, PNG and PDF, grayscale): fig1 anytime curve, fig2 success versus budget, fig3 success versus energy, fig4 dominant failure term, fig5 gaps.

## Deviations and notes

1. **Identity of O3 with step 4:** before the run it was checked that the generalized O3 of step 5 is identical to the O3 of step 4. Its condition is a fresh LP model for each run; a warm model left over from the previous run gives another vertex. So in Parts A and E each method builds its own LP model and that time counts as part of the method's time.
2. **"M5O3 at T":** it is the warm version of M5O3_B30 (O3 inside each candidate) cut at time T, as registered in advance. In Part E the search is really cut at 1 s.
3. **H-5A1 was voted on as defined in the registered form:** the smallest budget with 95th percentile ≤ 1 s. This budget (25) is the smallest value of the grid; rejecting the hypothesis means the budget should not be cut this far.
4. **References:** the reference M5_B30 was run again with the cold code of step 4 in a separate process.
5. **Part D** was dropped (no key).
