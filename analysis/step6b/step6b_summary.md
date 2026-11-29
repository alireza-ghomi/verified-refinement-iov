# Step 6b summary: fair baselines and harder exact instances

The registered plan is in `step6b_plan.md`. Setting: LS decision, internal evaluator E_erg. **Headline: success % on the independent evaluator K20000.** Times were measured in a single process on an Intel i7-4702MQ. No LLM or API was called and the authors' code did not change.

## Main table

| Method | Authors: success % | J | Energy | Time median / 95th percentile (s) | Simulator: success % | J | Energy | Time median / 95th percentile (s) |
|---|---|---|---|---|---|---|---|---|
| O0 (=M0) | 90.65 | 35.70 | 1163 | 0.012 / 0.014 | 80.24 | 42.56 | 1167 | 0.011 / 0.012 |
| O1 (LP + fixed point) | 90.89 | 34.07 | 1174 | 0.021 / 0.025 | 81.38 | 41.82 | 1176 | 0.018 / 0.022 |
| O2 (damped fixed point) | 92.26 | 33.91 | 1163 | 0.047 / 0.057 | 83.74 | 41.53 | 1177 | 0.042 / 0.050 |
| O3 | 94.52 | 30.41 | 1213 | 0.131 / 0.152 | 89.30 | 30.24 | 1317 | 0.125 / 0.139 |
| B1′ (normalized Lyapunov, V=10) | 90.65 | 35.69 | 1163 | 0.019 / 0.023 | 80.27 | 42.56 | 1167 | 0.016 / 0.019 |
| **B2′ (greedy with the exact evaluator, 0.1 grid)** | **96.13** | **29.41** | 1241 | 0.932 / **1.119** | **92.01** | **28.36** | 1381 | 0.615 / 0.790 |
| B2′-0.2 (0.2 grid) | 95.43 | 30.51 | 1251 | 0.306 / 0.366 | 90.90 | 28.87 | 1385 | 0.213 / 0.272 |
| Naive greedy (myopic, B2 of step 6) | 65.42 | 70.95 | 1762 | 0.042 / 0.057 | 68.34 | 64.56 | 1938 | 0.029 / 0.039 |
| M5O3@1s | 95.44 | 30.10 | 1210 | ≤ 1.0 | 90.32 | 30.07 | 1316 | ≤ 1.0 |

**Main finding:** when the greedy baseline was made fair and worked with the exact evaluator (B2′), it became better than O3 and even than M5O3@1s, on both data sets.
- **Version 0.1:** its 95th-percentile time on the authors' frames is 1.12 s and does not fit within the 1-s deadline.
- **Version 0.2:** it fits in 0.37 s and is still better than O3: +0.91 pp on the authors' frames, +1.60 on the simulator.

## Part A: diagnosis of the step-6 B1 and the V table for B1′

**Diagnosis of the step-6 B1** (V=1):

| Data | Slots | Queue term (mean) | Penalty term (mean) | Ratio (median) | Share of slots with all queues zero | BS work (mean / max, s) |
|---|---|---|---|---|---|---|
| Training | 800 | 0.283 | 43.55 | 0.008 | 0.00 | 1.000 / 1.000 |
| Authors | 100 | 0.348 | 33.37 | 0.011 | 0.10 | 0.998 / 1.000 |

- **The plan's assumption was not confirmed:** the virtual queues were not "about zero".
- **Cause:** the authors' LP has a capacity constraint, almost always brings the BS work to exactly 1 s, and `Q ← max(Q + 1 − 1, 0) = Q`. So the queues keep their initial value.
- **No effect:** the queue term is only about 1% of the penalty term, so B1 becomes O0.

**V table for B1′** (objective `V·(LP objective)/P0 + Σ Q·w`, with P0 = 43.55 on training):

| V | Success % (training) | J | Share of slots with a nonzero queue | Queue term | Penalty term |
|---|---|---|---|---|---|
| 1e-4 | 78.92 | 54.13 | 0.66 | 0.000 | 0.0001 |
| 1e-3 | 79.00 | 54.21 | 0.68 | 0.000 | 0.0013 |
| 1e-2 | 79.07 | 54.23 | 0.63 | 0.000 | 0.013 |
| 1e-1 | 79.32 | 50.89 | 0.78 | 0.050 | 0.122 |
| 1 | 81.06 | 42.08 | 0.93 | 0.185 | 1.002 |
| **10 ← chosen** | **81.10** | 41.99 | 1.00 | 0.283 | 10.0 |
| 100 | 81.07 | 42.00 | 1.00 | 0.283 | 100.0 |

- **Small V:** when V is small, the queue term dominates and the LP reduces offloading to bring the work of servers with a queue to zero. Success drops by 2 pp.
- **Chosen V:** with V=10 the queue is nonzero in all slots. Even so, the best B1′ is only **0.05 pp** away from O0 on training (O0 = 81.05%), i.e. below 0.2. Under item 4 this is reported as such and no further tuning is done.
- **Conclusion:** with the capacity constraint of the authors' LP, DPP in the form "capacity of 1 s per slot" cannot add anything. The real FIFO queue occurs within the slot, not between slots.

## Hypothesis verdicts (family 6b, one-sided, Holm, authors' frames, independent evaluator)

| Hypothesis | Difference (pp) | 95% CI | Holm | Verdict | With E_erg | Simulator (10 seeds, CI) |
|---|---|---|---|---|---|---|
| H-6bA: O3 > B1′ | +3.86 | [+3.48, +4.28] | <0.0001 | **confirmed** | confirmed | +9.03 [+8.53, +9.53] |
| H-6bB: O3 > B2′ | −1.61 | [−1.97, −1.27] | 1.0 | **rejected** | rejected | −2.72 [−3.01, −2.42] |
| H-6bC: O3 > max(O1, O2) | +2.08 | [+1.77, +2.39] | <0.0001 | **confirmed** | confirmed | +5.56 [+5.25, +5.87] |
| H-6bD: M5O3@1s > max(B1′, B2′, O1, O2) | −0.71 | [−1.00, −0.44] | 1.0 | **rejected** | rejected | −1.69 [−2.01, −1.38] |

**Difference of each method from O0** (authors / simulator, pp):

| Method | Authors | Simulator |
|---|---|---|
| O1 | +0.25 [−0.14, +0.65] | +1.14 |
| O2 | +1.62 | +3.49 |
| O3 | +3.87 | +9.05 |
| B1′ | +0.00 | +0.02 |
| B2′ | +5.48 | +11.77 |
| B2′-0.2 | +4.78 | +10.66 |
| M5O3@1s | +4.79 | +10.08 |
| Naive greedy | −25.23 | −11.91 |

## Part D: harder exact instances (B3′)

1 BS + 1 UAV, tasks of {1, 2} Mbit, each link with only m RB units, 0.25 grid, MILP in HiGHS with a 60-s limit. 50 instances for each N.

- **m on training:** for both N, m = 1.
  - Mean failures of O0 on training with m = 4, 3, 2, 1: for N=6 0.36, 0.36, 0.36, 0.60, and for N=8 0.90, 0.90, 0.94, 1.60.
  - For N=6 even m=1 did not reach the target "≥ 1 failure", so under the registered rule m=1 stayed.
- **Share of instances solved to proven optimality:** 100% for both N.

| N | Optimal failures (mean) | Method | Mean failures | Failure gap | Share reaching the optimal failures | J gap |
|---|---|---|---|---|---|---|
| 6 | 0.18 | O0 | 0.36 | +0.18 | 84% | +0.19 |
|   |   | O1 | 0.20 | +0.02 | 98% | −0.67 |
|   |   | O2 | 0.18 | 0.00 | 100% | −0.69 |
|   |   | O3 | 0.18 | 0.00 | 100% | −0.78 |
|   |   | B1′ | 0.36 | +0.18 | 84% | +0.19 |
|   |   | B2′ | 0.18 | 0.00 | 100% | −0.52 |
| 8 | 0.84 | O0 | 1.28 | +0.44 | 62% | +0.60 |
|   |   | O1 | 1.00 | +0.16 | 88% | −0.98 |
|   |   | O2 | 0.98 | +0.14 | 90% | −0.95 |
|   |   | O3 | 0.88 | +0.04 | 96% | −1.16 |
|   |   | B1′ | 1.28 | +0.44 | 62% | +0.60 |
|   |   | B2′ | 0.88 | +0.04 | 96% | −0.67 |

- **Failure gap:** O3 and B2′ almost reach the optimal failure count (100% and 96%). O0 and B1′ do not (84% and 62%).
- **Why the J gap is negative:** the continuous methods get a better J than even the 0.25-grid optimum.
- **MILP correctness:** the MILP solution was re-scored with the exact evaluator; the difference is at most 1e-6.
- **Figure:** `figures/fig_gap_exact_hard`.

## Part E (optional): sensitivity to the rate model (10 simulator seeds)

The DDPG start was trained under the original rate model and was not retrained. The run was multi-process, so the 1-s cut of M5O3 is approximate.

| Version | O0 | O3 − O0 | M5O3@1s − O0 | B1′ − O0 | B2′ − O0 |
|---|---|---|---|---|---|
| Original (table above) | 80.24 | +9.05 | +10.08 | +0.02 | +11.77 |
| Power split between RBs | 79.68 | +9.36 [+8.89, +9.83] | +9.92 [+9.47, +10.37] | +0.04 | +12.10 [+11.52, +12.68] |
| Cap of 7.4 bit/s/Hz | 71.47 | +6.46 [+6.10, +6.82] | +6.98 [+6.60, +7.36] | +0.02 | +9.07 [+8.41, +9.74] |

**Reading:**
- **Splitting power between RBs** changes almost nothing.
- **The spectral-efficiency cap** lowers the base success by 9 pp and all gains become slightly smaller.
- **The order of the methods** does not change in any version: B2′ > M5O3@1s > O3 >> B1′ ≈ O0.

## Deviations and notes

1. **The plan's assumption about the step-6 B1** ("the queues stayed about zero") was not confirmed by the data. The queues were constant, not zero. The cause of the lack of effect was the small size of the queue term. This was reported and the definition of B1′ stayed the definition of the plan.
2. **B3′ with N=6** did not reach the target "mean ≥ 1 failure for O0". Even with m=1 it was 0.6 on training and 0.36 on test. Under the registered rule m=1 was used.
3. **B2′ (0.1 grid)** has a 95th percentile of 1.12 s on the authors' frames, so version 0.2 was also reported. On the simulator the 95th percentile is 0.79 s.
4. **Part E** was run multi-process, as registered in the plan.

## Files

- **Plan:** `step6b_plan.md`.
- **Summary and results:** this file, `step6b_results.json`, `step6b_choice.json` (P0, diagnosis, V table, m).
- **CSV:** `step6b_authors_per_frame.csv`, `step6b_sim_per_slot.csv`.
- **Rows:** `step6b_b3_rows.jsonl`, `step6b_e_rows.jsonl`.
- **Figures:** `figures/fig_baselines` and `fig_gap_exact_hard` (PNG and PDF).
- **Paper numbers:** `paper_numbers_v4.json` and `paper_tables_v4.md`, i.e. a copy of v3 plus the 6b numbers.
- **Code:** `step6b_*.py`. **Logs:** `*.log`.
