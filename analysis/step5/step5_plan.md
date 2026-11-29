Translated from the original Persian record; content unchanged.

# Registered plan of step 5

This file was written before any run in step 5. Up to this moment only the code of the earlier steps and the initial specification of step 5 have been read. Any change after this is recorded as a deviation with its reason in `step5_summary.md`.

## General rules

- Work in `analysis/step5/`. Nothing from `q1_v13_queue/combo.py` or that folder is used. The authors' code does not change and the hashes of 972 files are checked at the end.
- The network is closed in all processes. The only exception is Part D, and only in the main process.
- **Main setting:** LS decision (K=200, seed 3000).
- **Headline number:** the independent K=20000 evaluator (seed 3001), in the "frozen" way of step 4: the allocation and the offloading fractions stay fixed and only the rates change. E_erg and E_auth (frozen) are also reported for each row.
- **Hypothesis verdicts are on the independent evaluator**, because that is the headline number. The verdict with E_erg is reported beside it and, if it differs, this is stated explicitly.
- **Statistics:** as in step 4. Paired frame by frame, circular block bootstrap with block 5 and 10,000 resamples within each load, Wilcoxon, Holm within each family.
- **Thresholds:** differences below 0.2 pp are noise. A gain below 0.5 is "practically negligible".
- **Verdict rules** are the rules of step 4:
  - Confirmed: Holm < 0.05 and the one-sided 95% lower bound above the threshold.
  - Rejected: upper bound below the threshold.
  - Otherwise: inconclusive.
- **Frames:** the same 100 frames as in steps 2 to 4 (20 frames per load).

## Fast version (all new methods)

- **Warm LP:** live HiGHS (`step3_fast.FastLP`) at all LP solve points, falling back to the cold LP whenever the warm solve fails (the same mechanism as `step4_b`).
- **Vectorized FIFO:** `fast_measure`.
- **Early stop:**
  - O3: a full round without acceptance, as before.
  - RB and power search: a round without acceptance.

## Part 0: audit

1. **Number of frames** per load is counted in the files `simulation_data_cvx_drl_resource_L.json`.
2. **Where ω3=5 and ω3=20 appear:** in the authors' code, in the paper text and in the simulator. The paper text is not in the folder, so the quotation from the earlier steps (Table I and Eq. 36a) is given.
3. **Environment:** CPU model and the versions of Python, NumPy, SciPy and HiGHS, and whether `DASHSCOPE_API_KEY` is defined. The key itself is never printed.

## Part A: real-time budget

### Methods

- **O3_Boff:** O3 with B_off∈{25, 50, 100, 200}. Its start is the best of O0, O1 and O2, as in step 4.
- **M5O3_B{B}_off{Boff}:** M5O3e of step 4 with B∈{5, 10, 30} and B_off∈{50, 200}.
  - Inside the search: M2 with the warm LP.
  - At the end: the O chain (O0/O1/O2 → O3) once with the given B_off.
  - With early stop, and with M0 as a final candidate.
- **References:**
  - O0 and M5_B30: with the same cold code as in step 4, in a separate process.
  - M5O3_B30: the warm version of `step4_fast` (O3 inside each candidate, without early stop).
  - All three must reproduce the step-4 E_erg number with a difference below 0.1 pp. If they do not, the work stops and this is reported.

### Time

All methods of Part A run on 100 frames in a single process, without any parallel work. Median, 95th percentile and maximum are reported.

### Anytime curve

For O3 (B_off=200) and M5O3_B30 (warm version):
- **One full run per frame:** every state that the internal evaluator scores (all scored fractions and allocations are valid) is recorded with its time if it is better than the best so far under the acceptance rule.
- **The best so far at the first moment** is the result of O0 on M0.
- **For each T∈{0.1, 0.25, 0.5, 1.0, 2.0}:** the last best recorded before T is returned. The time to build the LP model and the start is also counted. This is equivalent to a separate run with a deadline, because the search is deterministic.
- **assert:** the returned state is never worse than O0.
- **"M5O3 at T" and "O3 at T"** in the hypotheses and Part E are these.

### Hypotheses (family A, Holm)

- **H-5A1:** the smallest B_off with a 95th-percentile time ≤ 1 s is called B*.
  - d = (O3_B* − O0) − 0.8·(O3_200 − O0), with one-sided Wilcoxon d > 0.
  - The ratio gain(B*)/gain(200) is reported with the bootstrap.
  - Confirmed: Holm < 0.05 and the one-sided lower bound of d > 0.
  - Rejected: one-sided upper bound of d < 0.
  - If no B_off has a 95th percentile ≤ 1 s, the hypothesis is "rejected".
- **H-5A2:** M5O3@1s − O3@1s > 0. Verdict rule as for H-4A1 of step 4.
- **H-5A3:** M5O3@1s − O0.
  - Confirmed: Holm < 0.05, lower bound of the two-sided CI > 0 and mean ≥ 0.5.
  - Rejected: upper bound of the two-sided CI < 0.5.
  - Otherwise: inconclusive.

## Part B: energy cap

- **Rule:** a state whose Σ E (internal) is more than (1+ε)·Σ E(O0) gets the worst possible rank, so it is never accepted. With ε∈{0, 0.05, ∞}.
- **Methods:** O3 (B_off=200) and M5O3_B30 (warm).
- **Decomposition of the gain:** O3-noLocal is O3 in which only moves between the BS and the UAV are allowed.
  - Share of "BS/UAV redistribution" = gain(O3-noLocal)/gain(O3).
  - The remainder is the share of "moving to or from local computation".
  - The change in the mean local, BS and UAV fractions is also reported.
- **H-5B1:** O3_ε0 > O0, with the rule of H-5A2. The ratio gain(ε=0)/gain(∞) is reported with its CI.
- **Run:** multi-process, because time is not a criterion in this part.

## Part C: distance to the best known solution

- **Subset:** the even frames (0, 2, …, 18) of each load = 50 frames, without any random element.
- **C1, best known for P2:** on the M0 allocation (the same allocation as O3):
  - O3 with δ∈{0.2, 0.1, 0.05, 0.025} and B_off=5000 for each start.
  - Starts: the O3 start plus 20 random starts. Each random start is Dirichlet(1) fractions over the available branches of each vehicle, with seed `[load, frame, j]`.
  - The best under the acceptance rule is chosen.
- **C2, queue-free bound:**
  - With zero wait, the time of branch b for fraction x is `x·a_b`, with `a_local = D·c/f_l`, `a_BS = D/R_i + D·c/f_BS` and `a_UAV = D/R_u + D·c/f_UAV`.
  - A vehicle cannot meet the deadline only when `Σ_b 1/a_b < 1`. This is the closed-form solution of that small LP.
  - Because queue and capacity are removed, the number of these vehicles is a lower bound on the failures for that allocation.
- **C3, best known for P1:** M5O3 (O3 inside each candidate, warm) with B=300 from M0 and from 5 other starts. Each other start is 10 valid random moves (`random_proposals`) applied to M0 without checking, with seed `[load, frame, 77, j]`. The best among these 6 runs and M5O3_B30 is chosen.
- **Report:** failures(method) − failures(best) and failures − bound, per frame and on average, with E_erg. "Best known" is not a proven optimum; only the queue-free bound is a bound.

## Part D: real LLM proposer

- Only if `DASHSCOPE_API_KEY` and `DASHSCOPE_BASE_URL` are defined. Otherwise "Part D skipped: no key".
- **If it is run:**
  - The subset is the same as in Part C.
  - Cap of 2000 calls or 20 dollars.
  - B=10.
  - One retry, then "LLM error".
  - The key is never printed or saved.

## Part E: replication on the simulator (10 seeds × 5 loads × 20 slots)

- **Methods:** O0, O3 with B*, M5O3_B30 cut at T=1.0 s, and O3 with ε=0.
- **Allocation:** the DDPG of step 4.
- **Run:** in a single process, so that the 1-s deadline is meaningful.
- **Unit:** the seed. Paired t CI over 10 seeds for each load and for all. The slot-level bootstrap is secondary.
- **Rule:** "replicated" means the sign is the same as on the authors' frames and the CI does not contain zero.

## Part F

- **`paper_numbers.json` and `paper_tables.md`:** the main numbers of steps 2 to 5, recomputed from the stored per-frame data (comparisons with M0, hypotheses, replication criteria).
- **Change flag:** any number that differs by more than 0.1 pp from the `*_results.json` of the earlier steps is flagged.
- **ω3=20 sensitivity:** `J20 = J + 15·Σ(T−1)⁺` and the ranking of the methods.
- **5 figures** (PNG and PDF, readable in grayscale):
  1. Anytime curve.
  2. Success versus budget.
  3. Success versus energy.
  4. Dominant failure term for O0, O3 and M5O3.
  5. Distance to the best and to the bound.

## If time runs short

The following are dropped in this order and this is written in the summary:
1. C3.
2. B_off=50 in M5O3.
3. The slot-level bootstrap of Part E.
