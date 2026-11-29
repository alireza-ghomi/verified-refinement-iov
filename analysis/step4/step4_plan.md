Translated from the original Persian record; content unchanged.

# Registered plan of step 4

This file was written before any run in step 4. Up to this moment only the code (the authors', steps 2 and 3, and the `uavmec` simulator) has been read. Any change after this is recorded with its reason in the "Deviations" section of `step4_summary.md`.

## General rules

- Work in `analysis/step4/`. The authors' code does not change and the hashes of 972 files are checked at the end.
- No LLM or API is called and `socket.connect` is disabled in all processes.
- Main setting: LS decision and E_erg evaluation (K=200, seed 3000), as in step 3.
- Every main row is also reported under E_auth and under the independent K=20000 evaluator (seed 3001). **The headline number is the number of the independent evaluator.**
- **How the independent evaluation is done (analyst's decision):** the RB and power allocation and the offloading fractions all come from the LS decision and stay fixed (the "frozen" evaluation); only the rates change with the evaluator's samples. Reason: in O3 the offloading fractions themselves are the decision, and solving the LP again has no meaning. For methods whose solver is the LP (O0, O1, O2, M3, M5, C1, C2), the step-3 "LP solved again" version is also reported.
- **Statistics:** as in step 3. Paired frame by frame, circular block bootstrap with block 5 and 10,000 resamples and resampling within each load, Wilcoxon, Holm.
- **Noise:** differences below 0.2 pp are numerical noise and are not claimed.
- **Code:** steps 2 and 3 are used through import. `step2_stats.py` and `step3_stats.py` run when imported, so the statistics functions are copied.
- **LP:** in Part A all LPs are solved with the authors' original class (the same values as in step 3). In Part B, for speed, the warm LP of step 3 (`step3_fast.FastLP`) is used, which gives the same optimal objective but may choose another vertex (noise below about 0.2 pp, step 3).

## Part A: queue-aware offloading on the 100 authors' frames

### A0: diagnosis

For M0 and M0+removal-only with least-damage (k=2 and k=4, ranking with the LP as in step 3), under LS and E_erg, per frame and on average:

- Bits offloaded to each UAV and to the BS.
- Server utilization: work in cycles divided by the capacity in 1 s.
- Mean and maximum FIFO wait at each server (over the vehicles that use that server).
- The dominant delay term of the failed vehicles:
  - dominant branch = max {local, BS, UAV}.
  - If local: "local computation".
  - Otherwise max {transmission, queue, server computation} of that branch.
- For each removed RB: the type of link it was taken from (V2I or V2U) and the utilization of that link's server in M0.

**Decision rule about the "too much offloading" explanation:**

- **S1:** in M0 at least 25% of the failed vehicles have "queue" as the dominant term.
- **S2:** removal-only with k=4 reduces the total FIFO wait of all vehicles (upper bound of the 95% CI of the difference < 0).
- **S3:** removal-only with k=4 reduces the total bits offloaded to the servers (upper CI bound < 0).
- **Verdict:**
  - S2 and S3 both hold: "supported".
  - Only S2: "partly"; the queue decreases, but not through less offloading.
  - S2 does not hold: "not supported", and Part A stops after A0.
  - S1 is only reported.

### A1: offloading methods

None of them changes the RBs or the power.

- **O0:** the authors' LP (the same as M0).
- **O1:** M2 of step 2, unchanged (best iteration chosen by J).
- **O2:** a damped fixed point with `Q ← 0.5·Q + 0.5·Q_new` from the logged Qi/Qu, up to 20 iterations. It stops early if `max|ΔQ| < 1e-6`. The best iteration is chosen with the lexicographic rule (failures, then J). Q_new is the FIFO queues, as in M2 (Qu = the largest UAV queue of that vehicle).
- **O3:** direct local search on the fractions with the FIFO evaluator, without an LP.
  - Start: the best of O0, O1, O2 under the lexicographic rule.
  - Move: for each vehicle in order (first the failed ones with the worst delay, then the rest of the loaded vehicles by decreasing delay), for δ in the order 0.2, 0.1, 0.05, for each pair source ≠ destination in {local, BS, its own UAV, and the helper if V2V is active}: the amount `min(δ, source fraction)` is moved.
  - A branch without a rate does not become a destination. If the source fraction is zero, the move is rejected.
  - The first improvement is accepted (lexicographic rule) and the search continues from the next move of the same vehicle with the new state.
  - The vehicle order is rebuilt at the start of each round.
  - Stop: a full round without acceptance, or 200 evaluations.
  - By construction it is never worse than its start, and this is asserted in every frame.
- **O4:** only if the median time of O3 is ≤ 1 s. O3 with an alternative service order at the servers: non-preemptive SPT (the shortest job among the jobs that have arrived), and the better of FIFO and SPT is kept. EDF with the same 1-s deadline for all is the arrival order and is not run separately. Because the authors' evaluator has a fixed FIFO order, O4 is a "modified system" and is reported separately.

### A2: combinations

- O0 to O3 on the M0 allocation.
- **M5O3_B30 (main):** M5_B30 of step 3 (LS, without M4, with the guarantee fix) whose internal evaluator runs the full chain O0/O1/O2 → O3 for each candidate.
- **M5O3e_B30 (fast version, registered in advance):** O1 inside the search and O3 once at the end.
- **V2V** (R=150, k=2, random, 5 seeds) on the best method of Part A. Best means the highest independent K=20000 success among O0 to O3, M5_B30, M5O3_B30 and M5O3e_B30. In this case the pairs are scored with the extended LP (extended M2 if the starting solver is M2) and then O3 is run with the helper branch.

### A3: test of the paradox

removal-only (least-damage, k∈{2, 4}, without helpers) on O3 and on M5O3_B30.

- **Removal ranking (main):** each candidate is ranked with the chain O0 → O3. O1 and O2 are left out for cost. So the search can also exploit O3, and the test is harder. The final evaluation of the chosen state is with the full chain O0/O1/O2 → O3.
- **Secondary:** the same RBs as in step 3 (ranking with the LP) and then the full O chain.

### Hypotheses

Under LS and E_erg. Holm over the family {4A1, 4A2, 4A3 with k=2, 4A3 with k=4, 4A4}. The verdict is on E_erg, as in the initial specification, and the verdict with K=20000 is also reported separately. If the two verdicts differ, this is stated explicitly.

- **H-4A1:** O3 > O0.
  - Test: one-sided Wilcoxon.
  - Confirmed: Holm < 0.05 and one-sided 95% lower bound > 0.
  - Rejected: mean ≤ 0, or Holm ≥ 0.05 and two-sided upper bound < 0.2.
  - Otherwise: inconclusive.
- **H-4A2:** O3 ≥ M5_B30 − 0.2.
  - Test: one-sided Wilcoxon on d + 0.2 > 0.
  - Confirmed: Holm < 0.05 and the one-sided lower bound of d > −0.2.
  - Rejected: one-sided upper bound of d < −0.2.
  - Otherwise: inconclusive.
  - The ratio gain(O3)/gain(M5_B30) is reported.
- **H-4A3:** the removal-only gain on O3 is below 0.5 pp.
  - Test: one-sided Wilcoxon on 0.5 − d > 0 for each k.
  - Confirmed: for both k, the upper bound of the two-sided 95% CI < 0.5 and Holm < 0.05.
  - Rejected: for at least one k, the lower CI bound ≥ 0.5.
  - Otherwise: inconclusive.
- **H-4A4:** M5O3_B30 − O3 ≥ 0.5.
  - Test: one-sided Wilcoxon on d − 0.5 > 0.
  - Confirmed: Holm < 0.05 and one-sided lower bound ≥ 0.5.
  - Rejected: two-sided upper bound < 0.5.
  - Otherwise: inconclusive.

### Time

- **Single process** on 25 frames (0, 4, 8, 12, 16 of each load), with median and 95th percentile, for all methods of Part A.
- **Optimization:** the best method (same definition as above) is reimplemented with the warm LP and the vectorized FIFO of step 3 and timed on 100 frames. Target ≤ 1 s. The difference in results from the original version is reported.

## Part B: independent replication with the simulator, 10 seeds

### B0: the `authors_like` mode

`uavmec` has been unpacked in `analysis/step4/uavmec/` and `tests/test_core.py` is run first. The new mode is built with `Config(spectrum="authors_like")`. The earlier modes are not touched and a new file `uavmec/authors_like.py` is added.

**From the simulator:** mobility, task timing, UAV trajectories (`plan_all`), shadowing, UAV association.

**As in the authors' code:**
- Orthogonal spectrum with 55 RBs × 2 slots = 110 resources.
- Fast fading in dB, redrawn every second: Rayleigh for V2I and Rician K=5 with a random LoS phase for V2U, with the formulas of `test_channal.py`.
- The authors' sign: loss + FF.
- V2I path loss: `128.1+37.6·log10(d/1000)` with the simulator's shadowing.
- V2U path loss: the authors' formula (`fspl + p_los·(η_los−η_nlos) + η_nlos`).

**Output of each slot:** a frame in the exact JSON format of the authors (`task_loads`, `v2u_connection_matrix`, `v2i_abs`, `v2i_fast_fading`, `v2u_pathloss`, `v2u_fast_fading`, `Qi`, `Qu`, `detailed_allocation`, `power_matrix`, positions). As a result, the rate, the authors' LP (w1=1, w2=0.001, w3=0.2, constraint 0.9+0.2x), the authors' FIFO evaluator and all methods of steps 2 and 3 run on it unchanged.

**"Fixed historical" Qi/Qu:** the mean of the authors' stored Qi and Qu for each (total load, task level) over the 20 frames of that load. For an unloaded vehicle it is zero.

**DDPG allocation:**
- Action (M×4) → power in [9, 23] dBm, the same range as the authors' data.
- RB share by largest remainder over the 110 resources.
- Greedy choice of the resource with the lowest loss (loss + FF), as in `action_to_alloc`.
- No `reclaim`; the source keeps at least one RB (definition of steps 2 and 3).
- Tasks {0, 0.5, 1, 2} Mbit, 1000 cycles per bit, f_local = 0.5 GHz.

**The rest:** a table "simulator versus the authors' code" lists all remaining differences. LS and E_erg are the same code as in step 3. The direction and speed of vehicles are known in the simulator and are given directly to V2V, instead of being inferred from displacement.

### B1: sanity check (without tuning)

Distribution of the M0 statistics in `authors_like` (10 test seeds) versus the 100 authors' frames, for each load:
- Success.
- Number of failures per frame.
- Unloaded vehicles per frame.
- Server utilization.
- Share of failures by dominant term.

If success differs by more than 5 pp at a load, this is written down and the work continues.

### B2: runs

- **Data:** test seeds 0 to 9 and training seeds 100 to 107 × loads 30 to 50 × 20 slots, with `gen_episodes.py` in `authors_like` mode.
- **Training:** DDPG once with `train_ddpg.py authors_like` and the default 10,000 steps. Reward = −J with E_auth and the O0 solver, the same setting that the authors' DRL saw with the real fading. The training time is recorded and no tuning is done on the test seeds.
- **Methods under LS and E_erg:** M0, C1_B30 (one random seed per slot; the variability is covered by the 10 environment seeds), C2_B30, M3_B30, M5_B30, O3, M5O3_B30, removal-only (k=2, least-damage) on M0 and on O3, V2V (R=150, k=2, random, 5 seeds) on M0 and on the best method of Part A.
- **Under fresh and E_auth:** M0 and M5_B30.
- **Comparability:** the definition of removal-only on M0 is as in step 3 (ranking with the LP) and on O3 as in the main A3.

### B3: statistics and replication criteria

- **Unit:** the seed. For each seed the mean of the 20 slots of each load, and for "all" the mean of 100 slots.
- **Test:** paired t 95% CI over 10 seeds and exact Wilcoxon. Holm over the family R1 to R7 (scope "all").
- **Secondary:** slot-level block bootstrap (block 5 within each (seed, load)).
- **Evaluator:** E_erg for the criteria. K=20000 is also reported.
- **Rule:** "replicated" means the sign is the same as in steps 2, 3 and 4A and the CI does not contain zero. "Not replicated" means the CI contains zero or the sign is reversed.

**Criteria:**
- **R1:** C1_B30 − C2_B30 > 0.
- **R2:** C1_B30 − M3_B30 + 0.2 > 0; i.e. the lower CI bound of the difference > −0.2.
- **R3:** M5_B30 − M0 > 0.
- **R4:** the gain of M5_B30 under fresh and E_auth minus its gain under LS and E_erg > 0.
- **R5:** the removal-only gain on M0 > 0. If H-4A3 was confirmed, the upper bound of the removal-only gain on O3 must also be < 0.5.
- **R6:** O3 − M0 > 0.
- **R7:** the V2V gain on M0 > 0.
