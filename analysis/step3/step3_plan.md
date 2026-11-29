Translated from the original Persian record; content unchanged.

# Registered plan of step 3

This file was written before any run in step 3. Up to this moment only the authors' code has been read, and of the data only the results of step 2 are known. Any change after this is recorded with its reason in the "Deviations" section of `step3_summary.md`.

## General rules

- Work in `analysis/step3/`. The authors' code does not change and the hashes of 972 files are checked at the end.
- No LLM or API is called and `socket.connect` is disabled in all processes.
- Frames: the same 100 frames as in step 2 (loads 30, 35, 40, 45, 50, with 20 frames from each).
- Success (primary metric): the share of loaded vehicles with delay ≤ 1 without rounding. The authors' version (divided by 50) is also reported.
- J = D + 0.001E + 5·Σ(T−1)⁺.
- No parameter is tuned on the frames. The step-2 parameters stay fixed: 5 proposals per round, power step 3 dB, power range [9, 23], 5 M2 updates, rich threshold 0.7, and the condition that the source link keeps at least one RB.

## Part 0: audit

1. **Inventory of each frame:** position, load, unloaded vehicles, `v2i_abs`, `v2u_pathloss`, fading. Direction of motion and speed are not stored, so they are inferred from the displacement between frames. CPU cycles per bit (1000) and the local frequency (0.5 GHz) are code constants.
2. **Channel separation:**
   - `v2u_pathloss` is recomputed from the positions with the formula of `test_channal.py` and the largest error is reported.
   - `v2i_abs` equals PathLoss + Shadow and the shadowing is not stored separately. PathLoss is recomputed from the position and the residual is checked as shadowing (expected: mean near 0, standard deviation near 8 dB).
   - Because only the sum `v2i_abs` is needed, this separation has no effect on the result.
   - The reproduction of the stored rate from "recomputation + stored fading" is also reported.
3. **Counts:** unloaded vehicles in each frame and each load, and for each loaded vehicle the number of unloaded vehicles in the same direction within radii of 50, 100 and 150 m.

**Direction of motion (analyst's decision):** from the displacement from the previous frame to the current frame. The direction is valid only if the displacement lies entirely on one axis and its length is between 5 and 20 m. The rest (turn or leaving the scene) get an unknown direction and become neither helpers nor requesters. For frame 0, which has no previous frame, the displacement to frame 1 is used and this assumption is recorded. The speed is the length of the displacement.

## Part A: real channel information

### Evaluators

- `E_auth`: the step-2 evaluator with one stored fading sample per frame.
- `E_erg`: the rate of each RB equals `B·mean_k log2(1+SNR_k)` with K=200 samples and the authors' sign: `SNR_k = P + G − loss − FF_k − N` with `FF = 20log10|h|`, `N = sig2 + 10log10(180 kHz)`. The link rate is the sum of its RB rates divided by `N_TIMESLOTS`. Power is not split between RBs, the same convention as the authors'.
- `E_erg_phys`: the same with the physical sign `loss − FF_k`, for sensitivity analysis only.

**Decisions about the samples:**
- One set of K samples for Rayleigh and one set of K samples for Rician K=5 is generated with the fixed seed 3000 and is shared by all vehicles, RBs and methods. The samples are independent across k. This way Monte Carlo noise cannot make one RB look better than another, and the verifier does not accept it as an improvement.
- The Monte Carlo error is reported by comparing K=200 and K=20000, but K does not change.

### Decision information

- `fresh`: internal evaluator `E_auth` with the fading of the same frame.
- `LS`: internal evaluator `E_erg`. The methods see only the large-scale loss.

### Methods

M0, M1, M2, C1 (5 seeds), C2, M3 and M5 with B∈{10, 30}. M4 only under `fresh`. C2 is needed for H-A3 and has the same definition as in step 2.

**Added beyond the initial specification:** M6 is run with B∈{10, 30}, because the guarantee fix mentions it, but it does not take part in the hypotheses.

**M5 under LS:** without the M4 step, so the whole of B is spent on proposals. Under `fresh`, as in step 2, the M4 step uses one unit of B.

**Guarantee fix:** at the end, M5 and M6 compare the search result (with the M2 solver) and the M0 allocation (with the authors' LP) under the internal evaluator and return the better one according to the acceptance rule. On every frame it is asserted that the result is not worse than M0.

### Final evaluation

Each final state is scored under all three evaluators. As in step 2, the LP (or the M2 solver) is solved again on the rates of that evaluator. For sensitivity analysis a `frozen` column is also reported: the offloading fractions from the original decision stay fixed and only the rates change.

### Hypotheses (all under the LS decision and the E_erg evaluation, on 100 frames)

Holm is applied to these four one-sided Wilcoxon tests: A1, A2, A3 with B=10, A3 with B=30.

- **H-A1:** M5_B30 > M0 in success.
  - Confirmed: Holm < 0.05 and the one-sided 95% bootstrap lower bound > 0.
  - Rejected: mean difference ≤ 0, or Holm ≥ 0.05 and the two-sided 95% upper bound < 0.5 pp.
  - Otherwise: inconclusive.
  - If confirmed but the difference is below 0.5, "practically negligible" is written.
- **H-A2:** M1 is not better than M0.
  - Test: M1 > M0 one-sided.
  - Confirmed: Holm ≥ 0.05 and the two-sided 95% upper bound < 0.5.
  - Rejected: Holm < 0.05 and the one-sided lower bound > 0.
  - Otherwise: inconclusive.
- **H-A3:** C1 > C2 with the same B, for B=10 and B=30 separately.
  - The confirm and reject rule is as for H-A1.
  - The overall result is "confirmed" only if both are confirmed, "rejected" if both are rejected, and "inconclusive" otherwise.

## Part B: unloaded vehicles (V2V)

Only if Part 0 confirms the positions and the unloaded vehicles.

### Model

- **Helper:** an unloaded vehicle, in the same direction, with Euclidean distance ≤ R at the start of the frame, R∈{100, 150}. Its frequency is F_LOCAL.
- **Contact check:** with the inferred speeds and assuming constant velocity, the distance at t=1 must also be ≤ R. A possible turn during the frame is not modelled.
- **Matching:** loaded vehicles in order of the M0 delay under the internal evaluator (worst first). Each takes the nearest free helper.
- **Spectrum:** one sidelink RB means one frequency RB in both slots, so removing k RBs means removing 2k elements (t, r). These elements are taken from all links.
  - `random`: k random values of r with seed `[load, frame, k, seed]` and 5 seeds.
  - `least-damage`: greedily the r with the least damage under the acceptance rule (failure count, then J) under the internal evaluator, with the LP only and without helpers. On ties, the smaller r.
- **Link without RBs:** zero rate and the bound `γ = 0` in the LP, so the zero-rate loophole is closed.
- **Sidelink rate:** each pair's share is `k/n` RBs, where n is the number of active pairs. The rate is `(k/n)·B·C` with C under E_erg equal to `mean_k log2(1+SNR_k)`, and under E_auth equal to `log2(1 + mean SNR over the k RBs)` with one Rayleigh fading sample with seed `[load, frame, 99]`. The sign is the same as the evaluator's sign. Division by N_TIMESLOTS is not needed because the RB is taken in both slots.
- **Path loss:** `22.7·log10(max(d,3)) + 27 + 20·log10(2.4)` (f_v = 2.4 GHz). Shadowing with σ=3 dB, one symmetric value per pair with seed `[load, frame, 98]`. It is large-scale, so it is also seen under LS.
- **Power and noise:** power 23 dBm. Antenna gain 3+3 dB. Noise −174+9 dBm/Hz (noise figure 9 dB, the same value as the UAV receiver in the code and a typical value for a vehicle).
- **offloading:** a fourth branch h with a subclass of `TaskAllocationOptimizer`. Constraint `T ≥ h·(D/R_s + Dc/f_local)` and cost `w2·h·(P·D/R_s + κ·f_local²·D·c)`. The helper queue exists in the evaluator but, because each helper has one requester, it is always zero (assert). The time to return the result is ignored.
- **Energy:** transmission `P·t` and computation `κ·f_local³·t` are added to the total energy.
- **Correctness check:** the extended LP without helpers must reproduce the objective of the authors' LP (assert on test frames).

### Verification

1. The starting state S is scored with the internal evaluator.
2. k RBs are removed.
3. Pairs are tried one by one in matching order. Each pair stays only if it is better than the current state (which has paid the spectrum cost).
4. The final result is compared with S and, if it is not better, it returns to S and no RB is removed.

So not being worse than S holds by construction and is asserted on every frame.

### Runs

- Start from M0 with the extended LP and start from M5_B30 with the same solver that M5 returned (extended M2 or LP).
- `LS + E_erg` (main) and `fresh + E_auth` (reference).
- Table: R × k × removal rule. For `random`, the mean of 5 seeds in each frame.
- Report: number of active pairs, energy change, and the term that determines the delay of the failed vehicles (local, V2I, UAV, V2V).

### Hypotheses (cell R=150, k=2, random)

Holm over H-B1 and H-B2, one-sided. The confirm and reject rule is as for H-A1.

- **H-B1:** M0+V2V > M0 under LS and E_erg.
- **H-B2:** M5_B30+V2V > M5_B30 under LS and E_erg. The ratio of the gain on M5 to the gain on M0 is also reported.
- **H-B3:** `G_LS ≥ 0.7·G_fresh`, with G_LS the success gain of M0+V2V under LS and E_erg, and G_fresh its gain under fresh and E_auth. Bootstrap on `G_LS − 0.7·G_fresh`.
  - Confirmed: one-sided 95% lower bound > 0.
  - Rejected: one-sided 95% upper bound < 0.
  - Otherwise, or if G_fresh ≤ 0: inconclusive.

**Note:** because V2V is verified, H-B1 and H-B2 are partly in favour of the hypothesis by construction. So the size of the effect and the 0.5 pp threshold matter more than p.

## Part C: real time

- **Measurement:** a single-threaded process without parallel work, on 25 frames (frames 0, 4, 8, 12, 16 of each load). A full single-process run takes several hours, so this sample is chosen in advance. The main time comes from this run. The time of the parallel run is only a control.
- **Choice of the method to optimize:** the highest success under LS and E_erg in Parts A and B, without the C1 and C2 controls. On ties, the faster method.
- **Optimized version:** LP with a warm start where possible in HiGHS, vectorized evaluator, early stop when a round accepts nothing.
- **Target:** at most 1 s per frame. The median and the 95th percentile over all 100 frames are reported and success and J are compared with the original version. The difference is explained.

## Statistics

Paired and frame by frame, circular block bootstrap with block 5 and 10,000 resamples and resampling within each load, Wilcoxon, Holm. Per load and overall. The descriptive tests of each method against M0 and M1 are placed in separate families (metric, reference, evaluator and decision, scope). Only the hypotheses above are confirmatory.

The statistics functions cannot be imported from `step2_stats.py`, because that file runs the whole script when imported and rewrites the outputs. So the same definitions are repeated in `step3_stats.py`. The methods and the evaluator are imported from `step2_run.py`.
