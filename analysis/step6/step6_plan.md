Translated from the original Persian record; content unchanged.

# Registered plan of step 6

This file was written before any run in step 6. Any change after this is recorded as a deviation with its reason in `step6_summary.md`.

## General rules

- Work in `analysis/step6/`. Nothing from `q1_v13_queue/` is used. The authors' code does not change and the hashes of 972 files are checked at the end.
- **Setting:** LS decision (K=200, seed 3000). Internal evaluator E_erg. **Headline:** the independent evaluator K20000 (seed 3001, frozen). E_erg is also reported.
- **Statistics:**
  - Authors' frames: paired frame by frame, circular block bootstrap (block 5 × 10,000 within each load), Wilcoxon, Holm within each family.
  - Simulator: unit = seed, paired t over the seeds.
- **Thresholds:** a difference below 0.2 is noise and below 0.5 is negligible.
- **Verdict rule:**
  - Confirmed: Holm < 0.05 and one-sided lower bound > 0.
  - Rejected: mean ≤ 0, or Holm ≥ 0.05 and upper bound < 0.2.
  - Otherwise: inconclusive.
- **No tuning on test data:** V in B1 and the O3+ variant are chosen only on the training seeds (100 to 107, `authors_like`) and then fixed. Each is evaluated only once on the 100 authors' frames and the 10 test seeds.
- **LP:** the warm version with fallback to the cold LP (as in steps 5 and 5b) for all methods. Part 0 uses the authors' cold LP.
- **Time:** all decision times are measured in a single process. CPU: Intel i7-4702MQ.

## Part 0: audit (first; if it fails, stop and report)

1. **The authors' path versus our evaluator:** the authors' evaluation path (`LLM_Optimization_Loop.main`, lines 679 to 768) is copied into `step6/authors_eval_copy.py` and the rounding of line 774 is removed. On the 100 M0 frames, the delay of each vehicle is compared with our E_auth.
   - Pass: largest difference < 1e-6 s and 0 differences in success or failure.
2. **`audit_manual.py`:** a separate implementation with plain loops and no import from our evaluator:
   - Rate from the RBs and SNR (the authors' sign, full power on each RB, summed signal, divided by 2 slots).
   - FIFO: arrival = end of transmission, start = max(arrival, previous end), and then computation.
   - The initial remaining queue is zero, because the authors' evaluator has no remaining backlog.
   - Delay = maximum of the branches.
   - The offloading fractions are taken from the authors' cold LP and saved in a JSON; `audit_manual.py` reads only that JSON.
   - **Frames:** for loads 30, 40 and 50, the frame number is chosen with `numpy.random.default_rng(6).integers(0, 20, 3)`.
   - Pass: largest difference < 1e-6 s.
3. **`audit_walkthrough.md` and CSV:** the load-40 frame from item 2, with three vehicles: one dominated by local computation, one by queue and one by transmission. Choice: the first vehicle of each type in index order.
4. **LP check:** 20 frames (frames 0 to 3 of each load). The authors' class by direct import, versus our copy (`ExtendedLP` of step 3 and `FastLP`), in objective and fractions with tolerance 1e-6. A difference in fractions with an equal objective is reported as "multiple optimal solutions".

## Part B: O3+ (run before A, because A and C use it)

- **Variants** (all with a budget of 200 evaluations, δ∈{0.2, 0.1, 0.05}, and start from the best of O0/O1/O2):
  - **V1:** move order first BS↔UAV, then moves with local.
  - **V2:** best improvement for each vehicle (all moves of that vehicle are evaluated and the best improving one is accepted).
  - **V3:** iterated local search. O3 with 50 evaluations, then 3 rounds: 2 to 3 random vehicles of the best state (seed `[seed, load, slot, r]`) each move δ=0.2 between two random branches (1 evaluation), then O3 with 49 evaluations. The best is kept.
  - **V4:** V1 + V2.
- **Selection:** on 800 training slots (seeds 100 to 107 × 5 loads × 20, the DDPG allocation of step 4), in a single process.
  - Criterion: highest mean internal success (E_erg), provided the 95th-percentile time is ≤ 1 s.
  - On ties (difference below 0.05 pp), the lower J.
- **H-6B1:** O3+ > O3, on the authors' frames (independent evaluator). The 10 test seeds are also reported.
- **Gap closure:** on the 50 frames of Part C of step 5, `(failures O3 − failures O3+) / (failures O3 − failures best)`, with the best and the bound of step 5.
- **M5O3+@1s:** M5O3_B30 with O3+ inside each candidate, cut at 1 s.

## Part A: strong baselines (offloading layer, with the same O0 allocation)

### B1: Lyapunov drift-plus-penalty

- **Each slot:** the authors' LP (the same constraints and Qi/Qu) with the objective `V·(objective of the authors' LP) + Σ_s Q_s·w_s`.
  - w_s is the work sent to server s, in seconds (`D·γ·c/f_s`).
  - The virtual queue Q_s is for each server (the BS and each UAV), in seconds.
- **Queue update:** `Q_s ← max(Q_s + w_s − 1, 0)`, because the capacity of each slot is 1 s.
- **Order of the slots:** the frame number within each load, or the slot number within each (seed, load).
- **Initial queue:** Q_BS(0) = the mean stored Qi over the loaded vehicles. Q_UAV_u(0) = the mean Qu over the vehicles associated with u (or 0).
- **Choice of V** from {0.1, 1, 10, 100} on 800 training slots: the highest internal success, and on ties the lower J.

### B2: greedy schedule with the earliest finish time

- Vehicles are sorted by the smallest slack (`1 − delay of O0`).
- Each vehicle chooses its split over {local, BS, its own UAV} on the 0.1 grid (66 combinations) so as to minimize its own completion time, with the queues built by the vehicles already placed.
- On ties: less offloaded load, then the fixed order of the combinations.
- At the end, the exact FIFO evaluator.

### B3: exact solution on small instances

- **Generation:** the `authors_like` simulator, seeds 300 to 349 for each N (separate seeds), load 40, slot 0.
  - N∈{6, 8} loaded vehicles are chosen with `default_rng(seed)` among the vehicles associated with the most used UAV. If there are not enough, the rest are filled from unassociated vehicles, which have only the BS.
  - 1 BS and 1 UAV. The RB and power allocation is the DDPG allocation for those vehicles.
- **Problem:** fractions on the 0.25 grid (15 combinations for each vehicle with a UAV).
  - 15⁶ is more than 2·10⁶, so a MILP is used for both N: HiGHS in `scipy.optimize.milp`, with one binary per combination, FIFO order binaries with big-M, and a 60-s limit.
  - **Objective:** `1000·Σ failures + J`, i.e. the same lexicographic rule.
  - The MILP solution is re-scored with the exact evaluator.
- **Report:** failures and J for O0, O3, O3+, B1 (chosen V, single slot, with initial queue 0) and B2 versus the grid optimum. Also the gap and the share of instances solved to optimality.
- **Note:** continuous methods may be better than the 0.25-grid optimum. This is reported honestly.

### Runs and hypotheses

- B1 and B2 are run on the 100 authors' frames and the 10 test seeds and compared with O0, O3 and O3+.
- **Family A** (one-sided, Holm, authors' frames, independent evaluator):
  - H-6A1: O3 > B1.
  - H-6A2: O3 > B2.
  - H-6A3: M5O3@1s > max(B1, B2) in each frame.
- The effect on the simulator is also reported.

## Part C: scalability (simulator, `authors_like`)

- **Configurations:** N∈{30, 50, 75, 100} and U∈{3, 5, 8}.
  - 55 RBs and 2 slots stay fixed.
  - The area and the streets are scaled by √(N/50), together with the BS position and the starting ring of the UAVs.
  - Total load `0.8·N` Mbit, the same task distribution. Qi/Qu from the load-40 table.
  - Seeds 200 to 204, each with 20 slots.
- **Implementation:** all arrays are extended to 8 UAV columns (`s2.N_UAV = 8` in this process); unused columns have no association.
- **Starting allocation:** for all methods, heuristic.
  - RBs proportional to task size and maximum power: `action_to_alloc` with the action [1, 1, w, w] and `w = D/max D`.
  - If the number of links is more than 110: each loaded vehicle gets one V2I unit (largest task first) and the rest go to the V2U links of the largest tasks.
  - For N=50 and U=5 the DDPG start is also run.
- **Methods:** O0, O3, O3+, B1, B2, M5O3@1s, M5O3+@1s.
- **Report:** success, J, energy and time (median, 95th percentile, share ≤ 1 s), and plots of success and time versus N.

## Part E (optional): diagnosis of R4

- Fading correlation between slots, and statistics of loss, rate and number of links: `authors_like` versus the authors' frames.
- The gain of M5_B30 under fresh and LS for each load, from the step-4 Part B rows.
- Diagnosis only, with no tuning.

## Part D (optional): LLM sensitivity

- **Condition:** only if all four `LLM_*` variables are defined (read from the user environment variable store, as in step 5b).
- **Subset:** 50 even frames.
- **Methods:** L1 with B=30 (cap of 8 calls per frame), and L1-fewshot (our prompt plus the authors' few-shot examples from `llm_prompts/decision_sample.json`). Both against C1 with B=30 (5 seeds).
- **Cap:** 1000 calls or 5 dollars.

## Time budget and order of dropping

| Part | Estimated time |
|---|---|
| Part 0 | 20 minutes |
| Part B (training and test) | 40 minutes |
| Part A (plus B3) | 60 minutes |
| Part C | 90 minutes |
| Part E | 15 minutes |
| Part D | 60 minutes |

If time runs short, parts are dropped in this order and this is written in the summary:
1. Part E.
2. Part D.
3. The large configurations of C: first N=100, then U=8.
