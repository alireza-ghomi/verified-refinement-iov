# Step 6 summary: evaluator audit, strong baselines, a better O3, scalability

The registered plan is in `step6_plan.md`. Setting: LS decision, internal evaluator E_erg. **Headline: success % on the independent evaluator K20000.** Times were measured in a single process on an Intel i7-4702MQ. The authors' code did not change (the hashes of 972 files were checked at the end).

## Main table

| Method | Authors (100 frames): success % | J | Energy | Time median / 95th percentile (s) | Simulator (10 seeds × 100 slots): success % | J | Energy | Time median / 95th percentile (s) |
|---|---|---|---|---|---|---|---|---|
| O0 (=M0) | 90.65 | 35.70 | 1163 | 0.012 / 0.015 | 80.24 | 42.56 | 1167 | 0.011 / 0.013 |
| O3 | 94.52 | 30.41 | 1213 | 0.139 / 0.155 | 89.30 | 30.24 | 1317 | 0.131 / 0.144 |
| O3+ (= V3, iterated local search) | 94.37 | 30.88 | 1204 | 0.140 / 0.156 | 90.29 | 29.56 | 1312 | 0.132 / 0.144 |
| B1: Lyapunov DPP (V = 1) | 90.63 | 35.68 | 1163 | 0.020 / 0.022 | 80.26 | 42.56 | 1167 | 0.017 / 0.020 |
| B2: greedy earliest finish time | 65.42 | 70.95 | 1762 | 0.046 / 0.060 | 68.34 | 64.56 | 1938 | 0.033 / 0.043 |
| M5O3@1s | 95.39 | 30.11 | 1210 | ≤ 1.0 | 90.31 | 30.09 | 1316 | ≤ 1.0 |
| M5O3+@1s | 95.11 | 30.40 | 1207 | ≤ 1.0 | 91.45 | 29.26 | 1312 | ≤ 1.0 |

## Part 0: audit of the evaluator and the LP — **passed**

1. **The authors' path versus our evaluator:** the authors' own evaluation path was run in a copy without the rounding of line 774 and compared with our E_auth for M0 on 100 frames (5000 vehicles).
   - Largest and mean delay difference: **0.0**.
   - Difference in success or failure: **0**.
2. **Independent manual implementation (`audit_manual.py`):** standard library and plain loops only, on frames L30 f8, L40 f10 and L50 f10 (129 loaded vehicles).
   - Largest delay difference **2.2e-16** s and rate difference 8.9e-16 Mb/s.
   - **Passed.**
3. **Step by step:** `audit_walkthrough.md` and `audit_walkthrough.csv` (frame L40 f10). Vehicle 2 is dominated by local computation, vehicle 25 by queue, and vehicle 0 by transmission.
4. **LP on 20 frames:** the objective of our copies is the same as the authors' function (difference ≤ 3.8e-10), but the fractions are identical in only 6 frames.
   - **Reason:** the authors' LP has multiple optimal solutions (several vertices with the same objective).
   - **Effect on the evaluator:** the failure count is the same in all 20 frames (76 = 76 = 76). Only the mean J of the warm version is lower by 0.015.

## Selection on the training seeds (100 to 107, 800 slots, before any test)

| Variant | Success % (E_erg) | J | 95th-percentile time (s) |
|---|---|---|---|
| O3 | 89.78 | 29.95 | 0.165 |
| V1 (BS↔UAV first) | 89.77 | 30.02 | 0.165 |
| V2 (best improvement) | 88.42 | 34.32 | 0.162 |
| **V3 (iterated local search) ← chosen** | **90.64** | 29.36 | 0.162 |
| V4 (V1 + V2) | 88.42 | 34.32 | 0.163 |

For B1, success with V∈{0.1, 1, 10, 100} was practically the same (81.04 to 81.10%). Under the tie rule (below 0.05 pp), **V = 1** with the lower J was chosen.

## Hypothesis verdicts (authors' frames, independent evaluator, Holm)

| Hypothesis | Difference (pp) | 95% CI | Holm | Verdict | Simulator (10 seeds, CI) |
|---|---|---|---|---|---|
| H-6A1: O3 > B1 | +3.89 | [+3.51, +4.29] | <0.0001 | **confirmed** | +9.04 [+8.55, +9.53] |
| H-6A2: O3 > B2 | +29.10 | [+28.04, +30.14] | <0.0001 | **confirmed** | +20.96 [+20.31, +21.60] |
| H-6A3: M5O3@1s > max(B1, B2) | +4.76 | [+4.35, +5.19] | <0.0001 | **confirmed** | +10.06 [+9.58, +10.54] |
| H-6B1: O3+ > O3 | −0.14 | [−0.39, +0.12] | 0.69 | **rejected** | +0.99 [+0.76, +1.23] |

- **O3+ is better on the simulator, but not on the authors' frames.** O3+ was chosen on the training seeds. On the 10 test seeds of the same simulator its gain was replicated (+0.99), but it did not transfer to the authors' data (−0.14, within noise). M5O3+@1s relative to M5O3@1s is also −0.28 [−0.57, +0.02] on the authors' frames and +1.14 on the simulator.
- **Gap closure:** on the 50 frames of Part C of step 5, O3 has on average 2.38 failures, O3+ 2.46, the best known 1.42 and the queue-free bound 0.32. O3+ closed **−8%** of the remaining gap, i.e. nothing; it became slightly worse.
- **B1 (DPP) is practically the same as O0:** −0.02 pp. The cost of the virtual queue is very small compared with the scale of the authors' LP objective, and the virtual queues almost always stay at zero. So DPP in this form makes no difference. This is a weakness of the baseline in this setting, not a general weakness of the Lyapunov method.
- **B2 is very weak:** each vehicle minimizes only its own time. Jobs that arrive earlier delay the vehicles already placed.

## B3: exact solution on small instances (simulator, 1 BS + 1 UAV, 0.25 grid, MILP in HiGHS with a 60-s limit)

| N | Instances | Solved to optimality | Optimal failures | Optimal J | J gap: O0 | O3 | O3+ | B1 | B2 |
|---|---|---|---|---|---|---|---|---|---|
| 6 | 50 | 49 | 0.00 | 2.68 | +0.23 | −0.39 | −0.38 | +0.23 | −0.15 |
| 8 | 50 | 39 | 0.06 | 3.93 | +0.33 | −0.47 | −0.45 | +0.33 | −0.04 |

- **Failure gap** to the optimum: zero for O3 and O3+ for both N. For O0 and B1 +0.04 and +0.24, and for B2 +0.02 and +0.14.
- **Why the J gap is negative:** O3 and O3+ have continuous fractions and get a better J than even the 0.25-grid optimum. So on these instances O3 is at least as good as the grid optimum.
- **Limitation:** these instances are light and have almost no failures, so they are not a hard test for failures.
- **MILP correctness:** the MILP solution was re-scored with the exact evaluator; the J difference is at most 1e-6.

## Part C: scalability (simulator, 5 seeds × 20 slots, heuristic start; independent success %)

| N \ U | O0 | O3 | O3+ | M5O3@1s | M5O3+@1s | B1 | B2 |
|---|---|---|---|---|---|---|---|
| 30 / 3 | 92.3 | 96.5 | 96.6 | 98.4 | 97.5 | 92.4 | 74.8 |
| 30 / 5 | 94.3 | 98.4 | 99.4 | 99.7 | 99.8 | 94.3 | 78.4 |
| 30 / 8 | 94.4 | 99.3 | 99.8 | 100.0 | 99.9 | 94.4 | 79.9 |
| 50 / 3 | 73.2 | 75.5 | 82.9 | 77.7 | 85.4 | 73.1 | 53.6 |
| 50 / 5 | 87.1 | 90.2 | 92.7 | 91.6 | 93.5 | 87.1 | 59.6 |
| 50 / 5 (DDPG start) | 84.4 | 90.0 | 92.1 | 90.9 | 92.9 | 84.5 | 68.7 |
| 50 / 8 | 94.0 | 96.5 | 96.7 | 97.4 | 97.4 | 93.9 | 66.1 |
| 75 / 3 | 61.9 | 62.8 | 62.1 | 63.1 | 62.5 | 62.0 | 36.9 |
| 75 / 5 | 68.0 | 70.5 | 71.5 | 70.8 | 72.3 | 68.0 | 45.1 |
| 75 / 8 | 74.7 | 80.2 | 81.5 | 80.4 | 81.6 | 74.7 | 56.2 |
| 100 / 3 | 49.3 | 50.5 | 49.6 | 50.6 | 49.6 | 49.3 | 37.1 |
| 100 / 5 | 55.1 | 57.7 | 56.0 | 57.6 | 56.0 | 55.1 | 40.9 |
| 100 / 8 | 64.5 | 69.2 | 69.4 | 69.2 | 69.4 | 64.5 | 42.9 |

- **Time:** all methods fit within 1 s in all configurations (share ≤ 1 s equal to 1.0). The 95th-percentile time of O3 goes from 0.11 s (N=30) to 0.20 s (N=100). M5O3@1s uses the whole second up to N=75.
- **N=100:** the spectrum (110 units) is very small for this number of links, so the RB search stops early and its time is about 0.2 s.
- **Gain of O3 over O0:** it shrinks as the UAV capacity decreases (U=3) and the vehicles increase. O3+ has the largest gain at N=50 and U=3 (+7.4 relative to O3), but at N=100 with U=3 or U=5 it is below O3.
- **Figures:** `figures/fig_success_vs_N` and `fig_time_vs_N`.

## Part E: why R4 was reversed on the simulator (diagnosis only)

- **Fading:** in both data sets the fast fading is uncorrelated between slots (|ρ| < 0.01), and the V2I and V2U path loss and fading spread are almost the same (about 26 dB).
- **Starting allocation:** the simulator has fewer loaded links (50 to 68 versus 72 to 88), so each link has more RBs (V2U: 1.8 to 2.8 versus 1.2 to 1.5). The simulator's DDPG also selects RBs with the fading of the same slot, whereas the authors' DRL picks RBs almost at random (step 2).
- **Consequence for M0:** the simulator's M0 under fresh (true fading) benefits from the fading-based selection, but under LS and E_erg this benefit disappears.
  - At load 45, M0 is 78.0% under fresh and 71.0% under LS. At load 50 these are 67.0% and 59.6%.
  - So the LS starting point is weaker in the simulator and leaves more room for improvement for M5. The LS gain is +8.85 at load 45 and +8.14 at load 50, versus fresh with +5.07 and +7.01.
  - On the authors' frames M0 is almost the same under fresh and LS, and the fresh gain is always slightly larger.
- **Conclusion:** R4 was reversed because of the difference in the starting allocation (fading-aware DRL in the simulator), not because of the channel statistics.

## Part D: LLM sensitivity (optional) — **stopped under the rule**

- **Setting:** `qwen/qwen3-235b-a22b-2507` on OpenRouter, with the pinned provider DeepInfra (not the exact model of the paper).
- **Stop:** after **29 of 50 frames**, more than 5% of the calls failed even after retry: 10 of 194 calls, all with `APIConnectionError`. Under the rule the arm was stopped and the provider was not changed. Cost 0.11 dollars.
- **Results of those 29 frames (descriptive only):**
  - L1 (B=30) − C1: −0.19 with CI [−0.50, +0.12].
  - L1-fewshot (with the authors' few-shot examples) − C1: +0.14 with CI [−0.10, +0.39].
  - Both are within noise. The LLM again showed no added value.
  - Acceptance rate: L1 16.1%, fewshot 15.1% and C1 16.1%. Rate of invalid actions 2.5% and 4.9%.
  - Latency of each call: median 10.4 and 95th percentile 25.4 s. The time per frame of L1 has a median of 25.6 s.

## Deviations and notes

1. **B3:** full enumeration was not possible for any N (15⁶ > 2·10⁶), so MILP was used for both, as registered in the plan. 1 instance with N=6 and 11 instances with N=8 reached the 60-s limit. Their solution is the best found, not a proven optimum.
2. **The B3 instances were light** and had almost no failures. So the comparison is mostly on J. This was not anticipated in the plan and is stated explicitly in the results.
3. **Part D** was stopped because of connection errors under the pre-registered rule. No hypothesis was voted on with it.
4. **B1** with the chosen V became almost the same as O0. No other tuning was done on test data.
5. **Time of the cut methods:** the times of M5O3@1s and M5O3+@1s in the table are capped at 1.0 s, because the search is cut at 1 s.
6. **N=100 in Part C:** because the links were more than 110 units, the registered rule "one unit for each V2I link" was applied.

## Files

- **Plan:** `step6_plan.md`.
- **Summary and results:** this file, `step6_results.json`, `step6_d_results.json`, `step6_e.json`, `step6_audit.json`, `step6_choice.json`.
- **Audit:** `audit_walkthrough.md` and `audit_walkthrough.csv`.
- **CSV:** `step6_authors_per_frame.csv`, `step6_sim_per_slot.csv`, `step6_scal_per_slot.csv`.
- **Figures** (`figures/`, PNG and PDF): `fig_success_vs_N`, `fig_time_vs_N`, `fig_gap_exact`, `fig_o3plus_closure`.
- **Paper numbers:** `paper_numbers_v3.json` and `paper_tables_v3.md`, i.e. a copy of v2 plus step 6. The earlier files are untouched.
- **Code:** `step6_*.py`, `audit_manual.py`, `authors_eval_copy.py`. **Logs:** `*.log` and `step6_d_calls.jsonl` (without the key).
