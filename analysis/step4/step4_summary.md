# Step 4 summary: queue-aware offloading, the "removing spectrum helps" paradox, and replication with 10 seeds

The registered plan is in `step4_plan.md`. No LLM or API was called. The authors' code did not change: the hashes of 972 files were checked at the end and showed 0 changes. The main setting is the LS decision and the E_erg evaluation. **The headline number is success on independent samples (K=20000).** Differences below 0.2 pp are noise.

## Main table (all frames)

The "authors" columns are on the 100 published frames and the "simulator" columns on 10 seeds × 5 loads × 20 slots in `authors_like` mode. Delay, J and energy are with the internal evaluator. For the fresh rows, "success internal" is with E_auth.
\* Times are from multi-process runs, not from a run alone (see the "Time" section).

| Method | Authors: success % independent K20000 | Success % E_erg | Delay | J | Energy | Median time s* | Simulator: success % independent K20000 | Success % internal | Delay | J | Energy | Median / 95th percentile time s* |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| M0 (=O0) | 90.65 | 90.74 | 29.61 | 35.68 | 1163 | 0.04 | 80.24 | 80.25 | 28.19 | 42.56 | 1167 | 0.02 / 0.02 |
| C1_B30 | — | — | — | — | — | — | 83.72 | 83.72 | 27.92 | 41.88 | 1167 | 0.19 / 0.24 |
| C2_B30 | — | — | — | — | — | — | 81.30 | 81.29 | 28.56 | 43.13 | 1166 | 0.01 / 0.01 |
| M3_B30 | — | — | — | — | — | — | 82.45 | 82.48 | 28.06 | 42.29 | 1167 | 0.20 / 0.24 |
| M5_B30 | 92.70 | 92.79 | 28.67 | 33.46 | 1175 | 7.68 | 84.66 | 84.71 | 27.57 | 41.55 | 1177 | 1.00 / 1.23 |
| O1 | 90.92 | 91.01 | 28.84 | 34.06 | 1174 | 0.27 | — | — | — | — | — | — |
| O2 | 92.24 | 92.33 | 28.57 | 33.89 | 1163 | 0.87 | — | — | — | — | — | — |
| O3 | 94.56 | 94.65 | 27.07 | 30.42 | 1211 | 1.30 | 89.29 | 89.41 | 24.06 | 30.23 | 1317 | 0.27 / 0.33 |
| O4 (modified system, SPT) | 94.38 | 94.69 | 27.03 | 30.34 | 1215 | 3.42 | — | — | — | — | — | — |
| M5O3_B30 | 95.99 | 96.17 | 27.08 | 29.90 | 1210 | 38.11 | 90.90 | 91.14 | 24.05 | 30.02 | 1311 | 8.21 / 10.03 |
| M5O3e_B30 | 94.91 | 95.00 | 27.12 | 30.17 | 1207 | 8.78 | — | — | — | — | — | — |
| M0+removal-only k=2 | 93.01 | 93.06 | 29.43 | 35.83 | 1154 | 0.00 | 85.86 | 85.88 | 28.45 | 46.41 | 1161 | 0.80 / 0.99 |
| O3+removal-only k=2 | 94.86 | 94.95 | 27.05 | 30.59 | 1212 | 64.63 | 90.43 | 90.57 | 24.43 | 33.66 | 1303 | 19.22 / 23.18 |
| O3+removal-only k=4 | 94.79 | 94.92 | 27.03 | 30.58 | 1210 | 64.63 | — | — | — | — | — | — |
| M5O3_B30+removal-only k=2 | 95.00 | 95.16 | 27.00 | 30.00 | 1209 | 63.80 | — | — | — | — | — | — |
| M0+V2V | — | — | — | — | — | — | 87.31 | 87.33 | 25.23 | 33.45 | 1145 | 0.11 / 0.16 |
| M5O3_B30+V2V | 96.26 | 96.45 | 26.86 | 29.71 | 1195 | 6.83 | 92.28 | 92.46 | 23.49 | 29.35 | 1263 | 3.90 / 5.57 |
| M0 (fresh/E_auth) | — | — | — | — | — | — | — | 83.74 | 27.91 | 42.04 | 1172 | 0.00 / 0.00 |
| M5_B30 (fresh/E_auth) | — | — | — | — | — | — | — | 86.80 | 27.28 | 41.04 | 1180 | 1.04 / 1.27 |

## A0: diagnosis (LS decision, E_erg evaluation, 100 authors' frames)

| Case | Success % | Failures per frame | Mb offloaded | BS utilization | UAV utilization mean / max | BS wait mean / max s | UAV wait mean / max s | Total wait s | Dominant failure term % local/transmission/queue |
|---|---|---|---|---|---|---|---|---|---|
| M0 | 90.74 | 4.13 | 26.25 | 0.998 | 0.691 / 0.945 | 0.185 / 0.432 | 0.136 / 0.528 | 10.22 | 31/28/42 |
| removal-only|k2 | 93.06 | 3.10 | 25.98 | 0.993 | 0.682 / 0.932 | 0.164 / 0.402 | 0.122 / 0.468 | 8.77 | 43/26/30 |
| removal-only|k4 | 93.54 | 2.88 | 25.89 | 0.990 | 0.679 / 0.931 | 0.156 / 0.391 | 0.115 / 0.450 | 8.15 | 48/25/27 |

- **Removed RBs (k=4):** 36% were from V2U links and the rest from V2I. Only 8% of their holders had failed. The mean server utilization of those links was 0.95.
- **Verdict:** S1=True, S2=True, S3=True, so the "too much offloading" explanation **is supported**.
  - The BS is almost always saturated (utilization about 0.99).
  - The queue is the dominant term in 42% of failures.
  - Removing RBs from non-critical vehicles on busy servers changes the total wait by -2.07 s and the offloaded load by -0.36 Mbit (both with CI away from zero).
  - The effect on the load is small. The main mechanism is that the order and timing of arrivals at the FIFO queue change.

## Hypothesis verdicts of Part A (E_erg, Holm over the family)

| Hypothesis | A | B | Difference (pp) | 95% CI | Holm | Verdict |
|---|---|---|---|---|---|---|
| H-4A1: O3 > O0 | 94.65 | 90.74 | +3.91 | [+3.55, +4.29] | <0.0001 | confirmed |
| H-4A2: O3 ≥ M5_B30 − 0.2 | 94.65 | 92.79 | +1.86 | [+1.58, +2.14] | <0.0001 | confirmed |
| H-4A3: removal gain on O3 < 0.5 (k=2) | 94.95 | 94.65 | +0.30 | [+0.02, +0.57] | 0.0115 | inconclusive |
| H-4A3: (k=4) | 94.92 | 94.65 | +0.27 | [-0.01, +0.53] | 0.0045 | inconclusive |
| H-4A4: M5O3_B30 − O3 ≥ 0.5 | 96.17 | 94.65 | +1.52 | [+1.25, +1.80] | <0.0001 | confirmed |

- **Ratio of gains:** gain(O3)/gain(M5_B30) = 1.90. That is, queue-aware offloading alone gains almost twice the whole RB and power improvement of step 3.
- **The verdicts with independent K20000 samples** are the same: 4A1 confirmed, 4A2 confirmed, 4A3 inconclusive, 4A4 confirmed.
- **H-4A3 is inconclusive.** With O3 the RB-removal gain fell from about 2.8 to about 0.3 pp, but the upper CI bound is slightly above 0.5. On M5O3_B30, RB removal even **hurts** (about −1 pp). So most of the paradox came from the offloading layer, but proving "it is fully removed" is not possible with these data.
- **V2V on M5O3_B30** gains +0.27 pp (independent). This is below 0.5 and practically negligible.

## Part B: replication with the simulator (10 seeds, unit = seed)

| Criterion | Difference (pp, mean of 10 seeds) | 95% CI (t, 10 seeds) | Holm | Verdict |
|---|---|---|---|---|
| R1: C1_B30 > C2_B30 | +2.44 | [+2.24, +2.63] | 0.0068 | replicated |
| R2: C1_B30 ≥ M3_B30 − 0.2 | +1.24 | [+1.01, +1.47] | 0.0068 | replicated |
| R3: M5_B30 > M0 | +4.47 | [+4.10, +4.83] | 0.0068 | replicated |
| R4: gain fresh/E_auth > gain LS/E_erg | -1.41 | [-1.76, -1.05] | 1.0000 | not replicated |
| R5: removal gain on M0 > 0 | +5.63 | [+5.32, +5.94] | 0.0068 | replicated |
| R5: removal gain on O3 < 0.5 | +1.16 | [+0.92, +1.40] | 1.0000 | not required (H-4A3 not confirmed) |
| R6: O3 > M0 | +9.16 | [+8.66, +9.67] | 0.0068 | replicated |
| R7: V2V on M0 > 0 | +7.09 | [+6.49, +7.69] | 0.0068 | replicated |

- **Verdict with K20000:** R1 replicated, R2 replicated, R3 replicated, R4 not replicated, R5a replicated, R5b not required (H-4A3 not confirmed), R6 replicated, R7 replicated.
- **DDPG training:** 43 minutes, 10,000 steps on seeds 100 to 107. The validation J went from 39.38 to 38.61. The constant 0.5 policy is 39.80, so DDPG became only slightly better than the constant policy.

### B1: sanity check of M0 (without any tuning)

| Load | Success % simulator / authors | Failures per slot | Unloaded vehicles | BS utilization | UAV utilization | Dominant term % local/transmission/queue (simulator — authors) | Difference > 5 pp |
|---|---|---|---|---|---|---|---|
| 30 | 94.6 / 97.2 | 1.59 / 1.05 | 20.1 / 12.2 | 1.00 / 0.99 | 0.54 / 0.51 | 14/24/62 — 33/52/14 | no |
| 35 | 90.6 / 94.8 | 3.06 / 2.15 | 17.1 / 8.6 | 1.00 / 1.00 | 0.64 / 0.63 | 35/14/51 — 12/44/44 | no |
| 40 | 85.4 / 92.5 | 5.13 / 3.25 | 14.4 / 6.6 | 1.00 / 1.00 | 0.71 / 0.72 | 44/22/34 — 18/48/34 | yes |
| 45 | 71.0 / 87.5 | 11.01 / 5.55 | 11.7 / 5.3 | 1.00 / 1.00 | 0.77 / 0.78 | 65/19/16 — 29/30/41 | yes |
| 50 | 59.6 / 81.7 | 16.36 / 8.65 | 9.2 / 2.6 | 1.00 / 1.00 | 0.82 / 0.82 | 72/16/12 — 41/12/47 | yes |

The simulator has lower success at loads 40 to 50 and more unloaded vehicles, because its task generation differs from the authors'. This difference is more than 5 pp. No tuning was done and the work continued.

## Time

- **Fast version of the best method (M5O3_B30):** a single process on 100 frames. The warm LP of step 3 at every LP solve point, and vectorized FIFO.

| Version | Median s | 95th percentile s | % frames ≤ 1 s | Success % | Original success % | J | Original J | Frames with the same failures |
|---|---|---|---|---|---|---|---|---|
| warm | 3.63 | 4.24 | 23 | 96.15 | 96.17 | 29.90 | 29.90 | 89/100 |

- **The 1-s target was not reached for M5O3_B30.** Each candidate evaluation runs an O3 search with 200 FIFO evaluations. O3 alone (about 0.3 to 1.3 s) is the best real-time option.
- **Single-process timing of all methods on 25 frames was not done** (run interrupted: insufficient resources). The times in the main table come from 6- to 7-process runs and are valid only for relative comparison.

## Deviations from the plan

1. **Part B: warm LP and fallback to the cold LP.** The first run of Part B stopped after 6 of 50 jobs, because the warm HiGHS returned status "Unknown". For the continuation run, whenever the warm LP fails the model is rebuilt and the same LP is solved with the cold solver. The results of the first 6 jobs stayed unchanged.
2. **`authors_like`, one RB per link:** each loaded link gets one RB unit before the rest are divided. This was not in the plan. Reason: the authors' data have no empty loaded link, and an empty link opens the zero-rate loophole of the LP.
3. **The best method of Part A** under the registered rule became M5O3_B30, and the V2V of Parts A and B was run on it.
4. **Timing:** single-process timing of 25 frames was not done for all methods (run interrupted: insufficient resources). Only the fast version of the best method was run alone.
5. **What `authors_like` takes from the authors:** the spectrum and the 110 resources, the channel formulas and sign, the LP, the FIFO evaluator, historical Qi/Qu (mean of the authors' data for each load and task level) and the power range [9, 23].
6. **Remaining differences of the simulator from the authors' code:** mobility (three-street grid 50/150/250, turn probability 0.5, entry from the opposite edge), task generation (equal probabilities and adjustment until the load is reached), UAV trajectory planning (the simulator's SOCP), the way the association cost is normalized, the simulator's AR(1) shadowing, and the DDPG structure (shared actor, no discount). The direction and speed of vehicles in V2V were taken exactly from the simulator.
7. **Independent evaluation:** it is "frozen", i.e. the offloading fractions stay fixed (this was registered in the plan). For the LP methods, the "LP solved again" version is in `step4_results.json`.

## Files

- **Plan:** `step4_plan.md`.
- **Code:** `step4_common.py`, `step4_a0.py`, `step4_a.py`, `step4_b.py`, `step4_fast.py`, `step4_stats.py`, `step4_report.py`.
- **Simulator:** `uavmec/uavmec/authors_like.py` and the changes to `uavmec/scripts/gen_episodes.py` and `uavmec/scripts/train_ddpg.py`.
- **Output:** `step4_results.json`, `step4_a0.json`, `step4_a_per_frame.csv`, `step4_b_per_slot.csv`, `*.jsonl`, `*.log`.
