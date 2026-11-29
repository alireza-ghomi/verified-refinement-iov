Translated from the original Persian record; content unchanged.

# Registered plan of step 6b

This file was written before any run in step 6b. Any change after this is recorded as a deviation.

## General rules

- The same rules as in step 6. Work in `analysis/step6b/`. No LLM or API is called. `q1_v13_queue/` is not used. The authors' code does not change.
- **Setting:** LS decision, internal evaluator E_erg. **Headline:** the independent evaluator K20000 (frozen). E_erg is also reported.
- **Statistics:** as in step 6. Holm within the 6b family. In the simulator the unit is the seed (paired t).
- **Thresholds:** a difference below 0.2 is noise and below 0.5 is negligible.
- **Verdict rule:** as in step 6.
- **No tuning on the test data:** V in B1′ and the number of RBs in B3′ are chosen only on the training seeds (100 to 107) and then fixed.
- **Time:** the tests on the authors' frames and on the 10 simulator seeds are single-process. B3′ and Part E are multi-process and time is not a criterion in them.
- **LP:** the warm version with fallback to the cold LP, as in step 6.

## Part A: B1′

1. **Diagnosis of the step-6 B1** (V = 1, on the 800 training slots and the 100 authors' frames). For each slot:
   - The queue term Σ_s Q_s·w_s in the LP solution.
   - The penalty term = (total LP objective) − queue term.
   - The ratio of the two.
   - The share of slots in which all virtual queues are zero.
2. **Definition of B1′:**
   - Objective of each slot: `V·(objective of the authors' LP)/P0 + Σ_s Q_s·w_s`. Q_s and w_s are in seconds of work (work ÷ server capacity).
   - **P0:** the mean objective of the authors' LP for O0 per slot, over all 800 training slots. It is one fixed number and is used for all data.
   - **Queue update** as in step 6: `Q ← max(Q + w − 1, 0)`. The queue carries from one slot to the next slot of the same (seed, load) or the same load. The initial queue is the logged queue.
   - Mathematically this definition is the step-6 DPP with `V_eff = V/P0`.
3. **Choice of V** from {1e-4, 1e-3, 1e-2, 1e-1, 1, 10, 100} on the 800 training slots.
   - Rule: highest mean success; on ties (below 0.05 pp) the lower J.
   - **Report:** the full table, and the share of slots with a nonzero queue for each V.
   - **Registered prediction:** because the LP has a capacity constraint (w ≤ 1 s for each server in each slot), the queues will probably stay near zero with any V. If this happens, it is reported as such and the definition is not changed.
4. If the best V on training is less than 0.2 pp away from O0, this is stated and no other tuning is done.

## Part B: B2′ (greedy with the exact evaluator)

- **Order:** smallest slack under O0 (`1 − delay of O0`). On ties, the vehicle number.
- **Move:** for each vehicle in turn, all splits of the 0.1 grid over {local, BS, its own UAV} are tried (66 splits, or fewer if a branch has no rate). The current split is also a candidate.
  - For each candidate, the exact FIFO evaluator is run on all vehicles. The vehicles already placed keep their own split and the rest the O0 split.
  - The best under the rule (failures, then J) is kept.
- **Guarantee:** never worse than O0. This is asserted.
- **Time:** if the 95th percentile is more than 1 s, the version B2′-0.2 with the 0.2 grid (21 splits) is also reported. Both are run in any case.
- The step-6 B2 stays in the tables only under the name "naive greedy (myopic)".

## Part C: O1 and O2

Exactly the same functions as in step 4 (`step4_common.o1` and `o2`), on the authors' frames and the 10 test seeds.

## Hypotheses (family 6b, one-sided, Holm, authors' frames, independent evaluator)

- **H-6bA:** O3 > B1′.
- **H-6bB:** O3 > B2′ (0.1 grid).
- **H-6bC:** O3 > max(O1, O2) in each frame.
- **H-6bD:** M5O3@1s > max(B1′, B2′, O1, O2) in each frame.

All effects are reported on both data sets with CI.

## Part D: B3′ (harder exact instances)

- **Exact method:** the same MILP as in step 6 (1 BS + 1 UAV, 0.25 grid, FIFO order with big-M, 60-s limit).
- **Generator:** slot 0 of an `authors_like` episode with load 40 and the DDPG allocation, reduced to N∈{6, 8} vehicles as in step 6.
  - The task size of each vehicle is drawn from {1, 2} Mbit with equal probability (`default_rng([seed, 1])`).
  - Each link keeps only the first m units of its RBs, with m∈{4, 3, 2, 1}.
- **Choice of m (for each N separately):** on 50 training instances (episode seed `100 + j mod 8` and subset seed `1000 + j`, with j = 0 to 49), the largest m for which the mean failures of O0 is ≥ 1. If no m reaches this, m = 1.
- **Test:** 50 instances for each N with seeds 300 to 349, as in step 6.
- **Report:** for O0, O3, B1′ (single slot, with the logged initial queue), B2′, O1 and O2:
  - Mean failures, and the failure gap to the optimum.
  - Share of instances that reach the optimal failure count.
  - J gap.
  - Share of instances solved to proven optimality.

## Part E (optional, last): sensitivity to the rate model

- **Data and methods:** on the 10 test seeds: O0, O3, M5O3@1s, B1′ and B2′.
- **Two versions of the ergodic evaluator** (for the decision and for the independent evaluator):
  1. Power is split equally between the RBs of a link (SNR of each RB minus 10·log10(n)).
  2. The spectral efficiency of each RB is at most 7.4 bit/s/Hz.
- **Limitations:**
  - DDPG is not retrained. The DDPG start was trained under the original model.
  - The run is multi-process, so the 1-s cut of M5O3 under CPU contention is approximate.
  - If time runs short, only seeds 0 to 4 are run.
