# Step 3 summary: real channel information and help from unloaded vehicles (V2V)

Everything is on the same 100 frames stored by the authors. No LLM or API was called. The authors' code did not change: at the end 972 files were checked, with 0 changed, 0 removed and 0 added. The registered plan is in `step3_plan.md`.

## Main table: method × evaluator (LS decision, i.e. large-scale channel only)

Success means the share of loaded vehicles with delay ≤ 1 s. The delay, J and energy columns are with the internal evaluator (E_erg). Time is the median decision time in a single process over 25 frames. For the V2V rows only the internal evaluator was run.

| Method | Success % E_auth | Success % E_erg | Success % E_erg_phys | Success % ÷50 (E_erg) | Delay (E_erg) | J (E_erg) | Energy (E_erg) | Median time s |
|---|---|---|---|---|---|---|---|---|
| M0 | 90.77 | 90.74 | 90.35 | 91.74 | 29.61 | 35.68 | 1163.1 | 0.014 |
| M1 | 89.89 | 89.86 | 89.64 | 90.98 | 29.73 | 35.33 | 1167.5 | 0.014 |
| M2 | 91.20 | 91.01 | 90.72 | 91.98 | 28.84 | 34.06 | 1174.0 | 0.076 |
| M3_B10 | 90.91 | 91.22 | 90.59 | 92.16 | 29.48 | 35.03 | 1164.4 | 0.138 |
| M3_B30 | 91.22 | 91.72 | 90.99 | 92.60 | 29.37 | 34.62 | 1165.0 | 0.429 |
| C1_B10 | 91.18 | 91.46 | 90.84 | 92.39 | 29.35 | 35.15 | 1163.6 | 0.145 |
| C1_B30 | 91.61 | 92.30 | 91.53 | 93.14 | 29.04 | 34.52 | 1164.6 | 0.438 |
| C2_B10 | 90.09 | 90.15 | 89.84 | 91.24 | 29.90 | 35.56 | 1164.7 | 0.014 |
| C2_B30 | 90.04 | 89.95 | 89.77 | 91.06 | 30.20 | 35.71 | 1164.4 | 0.014 |
| M5_B10 | 91.57 | 92.19 | 91.26 | 93.02 | 28.77 | 33.78 | 1173.1 | 0.855 |
| M5_B30 | 91.71 | 92.79 | 91.48 | 93.56 | 28.67 | 33.46 | 1175.1 | 2.411 |
| M6_B10 | 91.52 | 92.47 | 91.16 | 93.26 | 28.91 | 33.85 | 1173.4 | 0.869 |
| M6_B30 | 91.42 | 92.80 | 91.10 | 93.56 | 28.85 | 33.66 | 1174.2 | 2.451 |
| M0+V2V|R150|k2|random | — | 92.12 | — | 92.94 | 28.87 | 33.95 | 1147.0 | 0.098 |
| M0+V2V|R150|k4|least-damage | — | 93.79 | — | 94.42 | 28.30 | 33.41 | 1134.1 | 3.477 |
| M5_B30+V2V|R150|k2|random | — | 93.55 | — | 94.22 | 28.26 | 32.43 | 1164.0 | 0.530 |
| M5_B30+V2V|R150|k4|least-damage | — | 93.99 | — | 94.60 | 27.95 | 32.24 | 1155.9 | 3.891 |

## The same table with the fresh decision (fading of the same frame, as in step 2)

| Method | Success % E_auth | Success % E_erg | Success % E_erg_phys | Success % ÷50 (E_auth) | Delay (E_auth) | J (E_auth) | Energy (E_auth) | Median time s |
|---|---|---|---|---|---|---|---|---|
| M0 | 90.77 | 90.74 | 90.35 | 91.78 | 29.60 | 35.64 | 1162.9 | 0.014 |
| M1 | 89.89 | 89.86 | 89.64 | 91.00 | 29.77 | 35.39 | 1167.5 | 0.014 |
| M2 | 91.20 | 91.01 | 90.72 | 92.16 | 28.82 | 34.10 | 1175.2 | 0.077 |
| M3_B10 | 91.44 | 90.93 | 90.60 | 92.36 | 29.43 | 34.90 | 1164.3 | 0.144 |
| M3_B30 | 91.91 | 91.18 | 90.68 | 92.78 | 29.36 | 34.57 | 1164.9 | 0.418 |
| C1_B10 | 91.50 | 91.17 | 90.73 | 92.43 | 29.35 | 35.12 | 1163.4 | 0.147 |
| C1_B30 | 92.24 | 91.64 | 91.20 | 93.09 | 29.03 | 34.53 | 1164.6 | 0.441 |
| C2_B10 | 89.91 | 89.85 | 89.53 | 91.08 | 29.98 | 35.65 | 1165.1 | 0.014 |
| C2_B30 | 89.80 | 89.84 | 89.49 | 90.96 | 30.36 | 35.91 | 1164.8 | 0.015 |
| M5_B10 | 93.06 | 91.08 | 90.69 | 93.80 | 28.36 | 32.95 | 1181.1 | 0.880 |
| M5_B30 | 93.40 | 91.29 | 91.00 | 94.12 | 28.28 | 32.81 | 1182.2 | 2.463 |
| M6_B10 | 92.84 | 91.07 | 91.06 | 93.62 | 28.66 | 33.35 | 1180.5 | 0.893 |
| M6_B30 | 93.14 | 91.06 | 90.68 | 93.88 | 28.54 | 33.16 | 1182.2 | 2.471 |
| M4 | 91.62 | 90.74 | 90.35 | 92.52 | 29.10 | 34.48 | 1172.2 | 0.019 |
| M0+V2V|R150|k2|random | 92.15 | — | — | 92.97 | 28.86 | 33.96 | 1147.0 | 0.094 |
| M0+V2V|R150|k4|least-damage | 93.88 | — | — | 94.50 | 28.40 | 33.88 | 1133.8 | 3.469 |
| M5_B30+V2V|R150|k2|random | 93.94 | — | — | 94.59 | 27.81 | 31.60 | 1172.8 | 0.532 |
| M5_B30+V2V|R150|k4|least-damage | 94.65 | — | — | 95.22 | 27.47 | 31.93 | 1161.5 | 3.899 |

## Hypothesis verdicts (LS decision, E_erg evaluation, 100 frames)

| Hypothesis | A | B | Difference (pp) | 95% CI | Holm | Better/equal/worse | Verdict |
|---|---|---|---|---|---|---|---|
| H-A1: M5_B30 > M0 | 92.79 | 90.74 | +2.05 | [+1.65, +2.48] | <0.0001 | 55/45/0 | confirmed |
| H-A2: M1 is not better than M0 | 89.86 | 90.74 | -0.88 | [-1.35, -0.42] | 1.00 | 14/49/37 | confirmed |
| H-A3: C1_B10 > C2_B10 | 91.46 | 90.15 | +1.32 | [+1.10, +1.52] | <0.0001 | 65/27/8 | confirmed |
| H-A3: C1_B30 > C2_B30 | 92.30 | 89.95 | +2.35 | [+2.08, +2.63] | <0.0001 | 80/14/6 | confirmed |
| H-B1: M0+V2V > M0 | 92.12 | 90.74 | +1.38 | [+1.13, +1.65] | <0.0001 | 60/40/0 | confirmed |
| H-B2: M5_B30+V2V > M5_B30 | 93.55 | 92.79 | +0.76 | [+0.47, +1.07] | <0.0001 | 40/60/0 | confirmed |
| H-B3: G_LS ≥ 0.7·G_fresh | +1.38 | +1.38 | +0.42 | one-sided lower bound +0.29 | — | ratio 1.00 | confirmed |

- **H-A1 was confirmed**, but the figure 2.05 is somewhat optimistic. The verifier and the final evaluator use the same 200 fading samples. With independent samples (K=20000) the gain becomes +1.48 and with E_auth +0.94 pp. Both are still above the 0.5 boundary.
- **H-A2 was confirmed:** the authors' LLM layer (M1) is not only not better, it is 0.88 pp worse.
- **H-A3 was confirmed,** but C2 is the M3 proposals without verification, not C1 without verification. Again, as in step 2, the verified random proposer (C1_B30) is better than M3_B30 (gain 1.56 versus 0.98 pp).
- **H-B1 and H-B2 were confirmed and also hold with independent samples** (+1.36 and +0.72). The gain on M5 is about 55% of the gain on M0, so the two gains do not fully add up. Because V2V is verified, getting worse is impossible and the small p is partly obtained by construction; the size of the effect matters more.
- **H-B3 was confirmed** (ratio 1.00). This was expected: the V2V help does not rely on fast fading.

## Key points

1. **The step-2 gain came mostly from fast fading and does not survive in the realistic case.** M5_B30, which decides with the fading of the same frame, has a 2.63 pp gain under E_auth, but only 0.55 under E_erg (Holm 0.085). M4 under E_erg is exactly M0. See the table below.
2. **With large-scale information there is still a real gain, but smaller:** M5_B30 with the LS decision has a gain of about 1.5 pp on independent samples. This gain comes mostly from the verified search over power and RB count.
3. **V2V has a small but stable gain:** about 1.4 pp on M0 and 0.7 on M5_B30, with the random-RB-removal variant. Energy also decreases, because with the authors' formula computing on the helper's CPU (0.5 GHz) is cheaper than on the BS and UAV. At load 30 the V2V gain is not significant, even though there are more unloaded vehicles, because there are fewer failures to fix. At load 50, 76% of the loaded vehicles have no helper.
4. **Warning about "least-damage":** RB removal with this rule raises the success of M0 by +2.59 pp **even without any helper** (k=4, independent samples). That is, throwing spectrum away "helps", which is physically meaningless. The cause is that the authors' LP does not see the FIFO queue and the 214-case removal search pushes the LP towards a better answer for the evaluator. So most of the gain in the least-damage cells is not due to V2V. The real share of V2V in those cells (k=4, independent samples) is about 0.38 on M0 and only 0.06 pp on M5_B30. The best method under the registered rule (M5_B30+V2V, R=150, k=4, least-damage) is the best for this reason.
5. **Real time:** the original version of the best method takes 6.3 s per frame. The optimized version has a median of 0.91 and a 95th percentile of 1.06 s (80% of frames ≤ 1 s). With early stopping the median is 0.74 and the 95th percentile 0.97 s (99% of frames ≤ 1 s). So the 1-s target is reached only with early stopping, and only approximately.

## Gain with the fresh versus the LS decision (success, difference to M0 on the same evaluator)

| Method (gain over M0) | Decision fresh, evaluation E_auth | Decision fresh, evaluation E_erg | Decision LS, evaluation E_erg | Decision LS, evaluation E_auth |
|---|---|---|---|---|
| M3_B30 | +1.14 [+0.89, +1.40] | +0.44 [+0.15, +0.74] | +0.98 [+0.74, +1.24] | +0.45 [+0.22, +0.71] |
| C1_B30 | +1.47 [+1.29, +1.65] | +0.90 [+0.68, +1.12] | +1.56 [+1.35, +1.77] | +0.84 [+0.69, +1.00] |
| M5_B30 | +2.63 [+2.27, +2.99] | +0.55 [+0.22, +0.90] | +2.05 [+1.64, +2.48] | +0.94 [+0.65, +1.24] |
| M4 | +0.86 [+0.64, +1.08] | +0.00 [+0.00, +0.00] | — | — |

## Success difference per load (pp, H = Holm)

| Method vs reference | 30 | 35 | 40 | 45 | 50 | All |
|---|---|---|---|---|---|---|
| M5_B30@LS/E_erg | +0.55 H=0.68 | +1.66 H=0.0181 | +3.10 H=0.0104 | +2.66 H=0.0198 | +2.30 H=0.0503 | +2.05 H=<0.0001 |
| M1@LS/E_erg | -0.24 H=1.00 | -1.35 H=0.0740 | -1.28 H=0.14 | -0.98 H=0.84 | -0.55 H=0.99 | -0.88 H=0.0045 |
| M0+V2V|R150|k2|random@LS/E_erg | +0.92 H=0.20 | +0.73 H=0.0181 | +1.45 H=0.0164 | +1.70 H=0.0174 | +2.12 H=0.0053 | +1.38 H=<0.0001 |
| M5_B30+V2V|R150|k2|random@LS/E_erg | +0.56 H=0.10 | +0.24 H=1.00 | +0.29 H=0.33 | +1.09 H=0.0176 | +1.63 H=0.0154 | +0.76 H=<0.0001 |
| M5_B30@fresh/E_auth | +0.71 H=0.95 | +1.93 H=0.0202 | +3.22 H=0.0103 | +3.99 H=0.0057 | +3.33 H=0.0083 | +2.63 H=<0.0001 |

## Check of over-fitting and RB removal (added after seeing the results)

Decisions were made on 200 samples and the same final state was re-scored with independent samples and with E_auth. The "removal-only" row means RB removal with least-damage without any helper.

| Method (reference: M0 or M5_B30) | Same K=200 samples | Independent K=20000 samples | E_auth |
|---|---|---|---|
| M5_B30 | +2.05 [+1.64, +2.47] | +1.48 [+1.12, +1.86] | +0.94 [+0.65, +1.24] |
| M0+V2V|R150|k2|random | +1.38 [+1.13, +1.65] | +1.36 [+1.13, +1.60] | +1.14 [+0.86, +1.43] |
| M5_B30+V2V|R150|k2|random | +0.76 [+0.48, +1.07] | +0.72 [+0.45, +1.02] | +0.61 [+0.35, +0.88] |
| M0+removal-only|k2 | +2.32 [+2.00, +2.63] | +2.22 [+1.89, +2.54] | +1.57 [+1.24, +1.92] |
| M0+removal-only|k4 | +2.80 [+2.40, +3.19] | +2.59 [+2.22, +2.96] | +1.66 [+1.27, +2.07] |
| M0+V2V|R150|k2|least-damage | +2.79 [+2.36, +3.25] | +2.59 [+2.14, +3.04] | +2.24 [+1.80, +2.70] |
| M0+V2V|R150|k4|least-damage | +3.05 [+2.60, +3.55] | +2.97 [+2.50, +3.46] | +2.49 [+1.99, +2.99] |
| M5_B30+removal-only|k4 | +0.83 [+0.41, +1.26] | +1.22 [+0.78, +1.66] | +0.91 [+0.53, +1.30] |
| M5_B30+V2V|R150|k4|least-damage | +1.20 [+0.72, +1.66] | +1.28 [+0.84, +1.71] | +1.38 [+0.95, +1.81] |

## Full V2V table

| Decision | Start | R | k | RB removal | Success % | Gain (95% CI) | Possible pairs | Active pairs | % frames with V2V | Energy change | Bottleneck of failures local/V2I/UAV/V2V | Median time s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| LS | M0+V2V | 100 | 2 | random | 91.97 | +1.23 [+0.98, +1.50] | 5.25 | 3.15 | 72 | -15.3 | 1.10/0.75/1.68/0.06 | 0.097 |
| LS | M0+V2V | 100 | 2 | least-damage | 93.37 | +2.63 [+2.21, +3.09] | 5.25 | 3.52 | 94 | -21.0 | 1.05/0.52/1.37/0.03 | 3.479 |
| LS | M0+V2V | 100 | 4 | random | 91.86 | +1.12 [+0.91, +1.33] | 5.25 | 2.75 | 58 | -19.1 | 1.22/0.73/1.65/0.04 | 0.095 |
| LS | M0+V2V | 100 | 4 | least-damage | 93.67 | +2.93 [+2.48, +3.41] | 5.25 | 3.80 | 94 | -27.4 | 1.11/0.48/1.22/0.03 | 3.479 |
| LS | M0+V2V | 150 | 2 | random | 92.12 | +1.38 [+1.13, +1.65] | 5.55 | 3.20 | 73 | -16.1 | 1.10/0.73/1.66/0.04 | 0.098 |
| LS | M0+V2V | 150 | 2 | least-damage | 93.53 | +2.79 [+2.34, +3.26] | 5.55 | 3.63 | 94 | -22.1 | 1.00/0.51/1.38/0.02 | 3.478 |
| LS | M0+V2V | 150 | 4 | random | 92.01 | +1.27 [+1.07, +1.47] | 5.55 | 2.80 | 58 | -19.8 | 1.21/0.74/1.60/0.03 | 0.096 |
| LS | M0+V2V | 150 | 4 | least-damage | 93.79 | +3.05 [+2.60, +3.55] | 5.55 | 3.87 | 94 | -29.0 | 1.08/0.50/1.21/0.00 | 3.477 |
| LS | M5_B30+V2V | 100 | 2 | random | 93.47 | +0.67 [+0.39, +0.98] | 5.25 | 1.78 | 50 | -10.1 | 0.85/0.62/1.43/0.02 | 0.518 |
| LS | M5_B30+V2V | 100 | 2 | least-damage | 93.78 | +0.99 [+0.61, +1.37] | 5.25 | 2.50 | 73 | -17.1 | 0.91/0.52/1.34/0.02 | 3.865 |
| LS | M5_B30+V2V | 100 | 4 | random | 93.32 | +0.53 [+0.33, +0.77] | 5.25 | 1.54 | 37 | -8.9 | 0.92/0.61/1.43/0.02 | 0.536 |
| LS | M5_B30+V2V | 100 | 4 | least-damage | 93.95 | +1.15 [+0.72, +1.58] | 5.25 | 2.42 | 72 | -19.4 | 0.90/0.48/1.29/0.05 | 3.884 |
| LS | M5_B30+V2V | 150 | 2 | random | 93.55 | +0.76 [+0.47, +1.07] | 5.55 | 1.92 | 52 | -11.1 | 0.84/0.62/1.41/0.02 | 0.530 |
| LS | M5_B30+V2V | 150 | 2 | least-damage | 93.90 | +1.11 [+0.68, +1.56] | 5.55 | 2.83 | 77 | -19.7 | 0.84/0.47/1.40/0.03 | 3.891 |
| LS | M5_B30+V2V | 150 | 4 | random | 93.39 | +0.60 [+0.41, +0.80] | 5.55 | 1.64 | 40 | -11.0 | 0.94/0.62/1.37/0.02 | 0.521 |
| LS | M5_B30+V2V | 150 | 4 | least-damage | 93.99 | +1.20 [+0.72, +1.69] | 5.55 | 2.52 | 73 | -19.2 | 0.89/0.46/1.33/0.02 | 3.891 |
| fresh | M0+V2V | 100 | 2 | random | 92.04 | +1.28 [+1.00, +1.58] | 5.23 | 3.11 | 72 | -15.1 | 1.12/0.72/1.66/0.06 | 0.097 |
| fresh | M0+V2V | 100 | 2 | least-damage | 93.43 | +2.66 [+2.24, +3.11] | 5.23 | 3.60 | 93 | -20.9 | 0.96/0.65/1.29/0.04 | 3.456 |
| fresh | M0+V2V | 100 | 4 | random | 91.93 | +1.16 [+0.92, +1.42] | 5.23 | 2.66 | 56 | -18.4 | 1.25/0.73/1.59/0.04 | 0.095 |
| fresh | M0+V2V | 100 | 4 | least-damage | 93.67 | +2.90 [+2.46, +3.38] | 5.23 | 3.71 | 90 | -26.9 | 0.98/0.61/1.23/0.02 | 3.455 |
| fresh | M0+V2V | 150 | 2 | random | 92.15 | +1.38 [+1.11, +1.66] | 5.56 | 3.13 | 73 | -15.8 | 1.12/0.70/1.63/0.07 | 0.094 |
| fresh | M0+V2V | 150 | 2 | least-damage | 93.67 | +2.90 [+2.42, +3.41] | 5.56 | 3.66 | 93 | -21.8 | 0.91/0.61/1.26/0.06 | 3.474 |
| fresh | M0+V2V | 150 | 4 | random | 92.09 | +1.32 [+1.07, +1.58] | 5.56 | 2.72 | 58 | -19.3 | 1.23/0.72/1.55/0.04 | 0.095 |
| fresh | M0+V2V | 150 | 4 | least-damage | 93.88 | +3.11 [+2.60, +3.66] | 5.56 | 3.97 | 93 | -29.1 | 0.93/0.56/1.23/0.03 | 3.469 |
| fresh | M5_B30+V2V | 100 | 2 | random | 93.95 | +0.55 [+0.28, +0.85] | 5.23 | 1.93 | 56 | -8.3 | 0.78/0.49/1.40/0.02 | 0.525 |
| fresh | M5_B30+V2V | 100 | 2 | least-damage | 94.48 | +1.07 [+0.71, +1.46] | 5.23 | 2.60 | 78 | -13.2 | 0.66/0.56/1.23/0.01 | 3.883 |
| fresh | M5_B30+V2V | 100 | 4 | random | 93.96 | +0.55 [+0.34, +0.79] | 5.23 | 1.58 | 40 | -10.2 | 0.82/0.52/1.34/0.02 | 0.532 |
| fresh | M5_B30+V2V | 100 | 4 | least-damage | 94.61 | +1.20 [+0.83, +1.60] | 5.23 | 2.66 | 78 | -17.4 | 0.74/0.48/1.17/0.02 | 3.883 |
| fresh | M5_B30+V2V | 150 | 2 | random | 93.94 | +0.54 [+0.29, +0.81] | 5.56 | 2.00 | 56 | -9.4 | 0.82/0.48/1.37/0.03 | 0.532 |
| fresh | M5_B30+V2V | 150 | 2 | least-damage | 94.60 | +1.20 [+0.78, +1.61] | 5.56 | 2.90 | 80 | -17.0 | 0.65/0.53/1.22/0.01 | 3.891 |
| fresh | M5_B30+V2V | 150 | 4 | random | 93.96 | +0.55 [+0.36, +0.76] | 5.56 | 1.62 | 40 | -10.7 | 0.84/0.51/1.33/0.02 | 0.517 |
| fresh | M5_B30+V2V | 150 | 4 | least-damage | 94.65 | +1.25 [+0.83, +1.69] | 5.56 | 3.02 | 80 | -20.7 | 0.73/0.50/1.14/0.02 | 3.899 |

In the table above the V2V bottleneck is almost never decisive for the failed vehicles; the largest reduction is seen in the UAV and V2I terms. The time of the least-damage cells includes the removal search (about 214 LP solves).

## Part C: real time

The time of all methods is given in the main tables: a single process, 25 preselected frames. The method optimized under the registered rule is the non-control method with the highest success under LS and E_erg: M5_B30+V2V, R=150, k=4, least-damage.

| Version | Frames | Median s | 95th percentile s | Max s | % frames ≤ 1 s | Success % | Original success % | J | Original J | Frames with the same failure count |
|---|---|---|---|---|---|---|---|---|---|---|
| Original (not optimized) | 25 | 6.35 | 6.79 | 7.11 | 0 | 93.94 | 93.94 | 32.34 | 32.34 | 25/25 |
| Optimized: warm LP + vectorized FIFO + capacity cache | 100 | 0.91 | 1.06 | 1.09 | 80 | 94.03 | 93.99 | 32.31 | 32.24 | 92/100 |
| Optimized + early stop | 100 | 0.74 | 0.97 | 1.01 | 99 | 93.94 | 93.99 | 32.42 | 32.24 | 78/100 |

- **The optimized version** has the same method and the same rules. Changes: one live HiGHS model per frame that changes only the modified entries and starts from the previous basis, FIFO without loops, and a per-vehicle capacity cache.
- **Equivalence check:** the LP objective differs from the original LP by at most 2e-9, and delay and energy differ from the original evaluator by at most 4e-16 and 2e-13.
- **Why the answer differs slightly:** the LP has no unique optimal solution (several vertices with the same objective). The warm start can reach another vertex, which FIFO sees slightly differently. The warm version has the same failure count in 92 of 100 frames; the difference in mean success is +0.04 pp. Even a 1e-15 difference in rates moved the result of the early version by 0.14 pp. So differences below about 0.2 pp in this model are numerical noise.
- **Early stopping** changes the answer on purpose, because the search stops earlier: success 93.94% versus 93.99%.

## Part 0: data audit

- **Stored in each frame:** positions of vehicles and UAVs, load, association, `v2i_abs`, `v2u_pathloss`, fast fading, allocation and power.
- **Not stored:** direction, speed and lane. Direction was inferred from the displacement between frames; for 18% of vehicles it stayed unknown (turn or leaving the scene) and they were left out. The largest step is 33.5 m, so the frames are consecutive and 1 s apart.
- **Constants:** CPU cycles per bit (1000) and the local frequency (0.5 GHz) are code constants and are not stored per vehicle. Loads are only 0, 0.5, 1 and 2 Mbit.
- **Channel:**
  - `v2u_pathloss` was rebuilt from the positions with an error of 0.0 dB. In the code, V2U has no shadowing.
  - `v2i_abs` is the sum of path loss and shadowing. Its residual after subtracting the rebuilt path loss has mean 0.22 and standard deviation 8.05 dB (authors: 8), and its frame-to-frame correlation is 0.77. So the shadowing is the correlated shadowing of the code.
  - The stored rates were reproduced from "rebuilt + stored fading" with an error of at most 1e-10 Mbit/s.

| Load | Unloaded vehicles per frame (mean, min to max) | Same direction within 50 m | Same direction within 100 m | Same direction within 150 m | No helper at R=150 with the contact check |
|---|---|---|---|---|---|
| 30 | 12.2 (9 to 18) | 0.21 | 0.68 | 1.10 | 42% |
| 35 | 8.6 (5 to 12) | 0.20 | 0.49 | 0.76 | 53% |
| 40 | 6.6 (3 to 12) | 0.16 | 0.50 | 0.79 | 52% |
| 45 | 5.3 (1 to 9) | 0.12 | 0.35 | 0.56 | 61% |
| 50 | 2.6 (0 to 6) | 0.08 | 0.20 | 0.29 | 76% |

## Result of the guarantee assert

- **All asserts passed:** 12900 in the main run (129 per frame) and 3225 in the timing run.
- **Coverage:** M3, M4, M5, M6, C1 and all V2V runs. With the guarantee fix, M5 and M6 are now never worse than M0 under the internal evaluator; in step 2 this was violated in 8 of 300 runs. M5 returned M0 itself in about 5% of frames.
- **The guarantee is only on the internal evaluator.** On the other evaluators, the number of frames that became worse than M0 under the acceptance rule:

| Method | fresh: E_auth (internal) | fresh: E_erg | fresh: E_erg_phys | LS: E_auth | LS: E_erg (internal) | LS: E_erg_phys |
|---|---|---|---|---|---|---|
| M3 | 0/200 | 44/200 | 41/200 | 54/200 | 0/200 | 33/200 |
| C1 | 0/1000 | 124/1000 | 133/1000 | 120/1000 | 0/1000 | 74/1000 |
| M5 | 0/200 | 37/200 | 32/200 | 25/200 | 0/200 | 24/200 |
| M6 | 0/200 | 65/200 | 56/200 | 48/200 | 0/200 | 37/200 |

## Deviations and assumptions

1. **Fading samples in E_erg:** one set of 200 is shared by all vehicles and RBs (this was registered in the plan). With K=200 and the authors' sign, the Monte Carlo error at low SNR is up to 22% (mean 6.7%), because `1/|h|²` has a heavy tail. K was not changed.
2. **K=20000 evaluator (added):** it was added after the Part 0 audit and before the main run, for M0, M1 and M5_B30 only. M5_B30 under it is 92.18%.
3. **Check with independent samples and "removal-only" (after seeing the results):** they were added because the gain of M5_B30 under K=20000 was smaller and least-damage with k=4 came out better than with k=2. The hypothesis verdicts were given with the registered rules on the main data, and these checks did not change them.
4. **M6 added:** M6 was run because the guarantee fix mentioned it, but it is not in the hypotheses. Under LS it is almost equal to M5.
5. **M5 under LS:** it has no M4 step, because RB selection without fading is meaningless.
6. **Statistics:** the statistics functions were not imported from `step2_stats.py`, because that file rewrites the step-2 outputs when imported. The same definitions were repeated in `step3_stats.py`. The evaluator and the methods were imported from `step2_run.py`, and its `compute_rates` was attached to a dispatcher in memory only.
7. **Direction and contact:** for frame 0 the displacement to frame 1 was used, which is future information. Contact was checked assuming constant velocity, and turning within the frame was not modelled. Distance is Euclidean, so a parallel street within radius R also counts.
8. **Sidelink:**
   - Each sidelink RB is one frequency RB in both slots. Noise figure 9 dB.
   - Power is not split between RBs, as in the authors' convention.
   - Under E_auth one Rayleigh fading sample with a fixed seed was generated per frame, because the data have no V2V fading.
9. **least-damage:** ranked with the LP only (without M2) and without helpers. This was in the plan; its side effect is given in point 4.
10. **Timing:** done on 25 preselected frames, not 100, because a full single-process run would take several hours. The optimized version was timed on all 100 frames. The `time_s` column in `step3_per_frame.csv` comes from the 6-process run and is only a control.
11. **Warm start:** HiGHS was used through `highspy`, which was in the environment. Warm start means a live model and a retained basis, not an explicit transfer of the basis. The per-vehicle capacity cache was added after profiling. None of these changes any parameter of the method.
12. **frozen column:** (offloading fractions from the decision, rates from the evaluator) is in `step3_per_frame.csv`, but the verdicts are based on the main evaluation with the LP solved again, as in step 2.

## Files

- **Plan:** `step3_plan.md`.
- **Code:** `step3_common.py`, `step3_audit.py`, `step3_run.py`, `step3_stats.py`, `step3_holdout.py`, `step3_fast.py`, `step3_report.py`.
- **Output:** `step3_audit.json`, `step3_rows.jsonl`, `step3_per_frame.csv`, `step3_results.json`, `step3_holdout.json`, `step3_timing.jsonl`, `step3_fast*.json`.
- **Logs:** `*.log`.
