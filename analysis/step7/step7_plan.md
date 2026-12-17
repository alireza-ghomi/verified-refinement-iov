Translated from the Persian record as edited for publication (see the note below); the translation does not change the content.

Edited for publication on 24 Nov 2026, after hashing: wording that named who approved or carried out each step was made impersonal. Hypotheses, decision rules, methods, numbers and the recorded deviations themselves are unchanged.

# Final plan of step 7

Written: 2026-11-22 23:41 +0330. **Approved: 2026-11-23.** Finalized: 2026-11-23 19:03 +0330, before any run.
From now on this file is fixed and any deviation is recorded in `step7_deviations.md`.

## Decisions (23 November 2026)
| Item | Decision |
|---|---|
| Shared neighbourhood and SA grid | as defaulted in this plan, tuning only on the training seeds |
| Main comparison with O3-from-O0 | approved; all methods start from one point |
| Tabu | **not run** |
| 30 simulator seeds | **not run** |
| Block-size sensitivity (3, 5, 10) | only on these outputs, without a new run |

## 0. What we already know
- The results of O0, O3, B2′ and M5O3@1s on these same 100 frames and these same 10 seeds have been seen. So this step is not a blind test. The results of R-off, SA and Tabu have not been seen.
- C1 (random over RB and power) was on par with M3. This may have shaped our expectation of R-off.

## 1. Fixed data
- 100 published frames (loads 30 to 50) and 10 simulator test seeds (0 to 9, five loads, 20 slots) with the same DDPG.
- Tuning only on the training seeds 100 to 107. No tuning on the test data.
- Decision with E_erg (K=200, seed 3000). Headline with K20000 (seed 3001) and a fixed decision: the allocation and the ratios do not change and the LP is not solved again.

## 2. Methods
Common: start from O0, offloading ratios only, the exact FIFO evaluator, **200 evaluations per frame** (the evaluation of the start is not counted), and output = the best state under the existing rule of the code: fewer failures, or equal failures and J lower by more than 1e-9.

Shared neighbourhood: one loaded vehicle, one pair of branches (source, destination) with a positive rate and a nonzero source, and δ from {0.2, 0.1, 0.05}. Amount moved min(δ, source share).

- **R-off:** in each evaluation one move drawn uniformly (vehicle, then a valid pair, then δ). Only improvements are accepted.
- **SA:** the same random move. Energy = 1000×F + J. A worse move becomes the current state with probability exp(−Δ/T), but the output is updated only under the common rule. Geometric temperature from T0 to T0×r over 200 steps. Training grid: T0 from {0.03, 0.1, 0.3, 1, 3} and r from {0.1, 0.01}.
- **Tabu:** not run, by project decision.
- **O3-from-O0:** the same O3 starting from O0 for a fair comparison, because the O3 of the paper starts from the best of O0, O1 and O2.
- **Reference:** O0, O3, B2′-0.2 and M5O3@1s. The last two do not have a budget of 200 and are compared only descriptively.

Parameter choice: highest training success on E_erg, then lower J, then smaller T0 or L. The choice is recorded in `step7_choice.json` before any test run.

Randomness: five repeats with seed [load, frame, 700+k]. On the simulator [seed, load, slot, 700+k]. Unit of analysis = mean of the five repeats.

## 3. Hypotheses
Main family F7 (five tests, Holm, published frames, K20000):

| Hypothesis | Direction | Type |
|---|---|---|
| H-7A | R-off > O0 | superiority |
| H-7B | SA > O0 | superiority |
| H-7C | O3-from-O0 ≥ R-off − 0.2 | non-inferiority |
| H-7D | O3-from-O0 ≥ SA − 0.2 | non-inferiority |
| H-7E | SA ≥ R-off − 0.2 | non-inferiority |

Replication family S7: the same five hypotheses on the simulator, with a separate Holm. The Tabu family is not run.

## 4. Decision rule
- Superiority confirmed: one-sided Holm p < 0.05, lower bound of the 95% CI > 0 and mean ≥ 0.2 pp.
- Non-inferiority confirmed: one-sided Holm p for d+0.2 below 0.05 and lower bound of the 95% CI greater than -0.2.
- Rejected: upper bound of the 95% CI below the threshold (0.2 for superiority, -0.2 for non-inferiority). Otherwise: inconclusive.
- "Equal" only if the whole CI is within ±0.2.
- Frames: paired Wilcoxon and circular block bootstrap (block 5, 10000 times, within each load). Simulator: unit = seed, t interval and Wilcoxon.

## 5. Time
One process, without concurrent work. Median, 95th percentile and share ≤ 1 s. The budget is a number of evaluations and the time is not cut.

## 6. Output (data only)
- Success by load.
- Delay of each loaded vehicle for the CDF.
- Frame-by-frame gain of O3 and M5O3@1s relative to O0.
- Decision time of each method.
- Raw rows, Persian summary, deviation file, check of the hashes of 972 files and key search. No paper text is written.

## 7. Stop
No API or network. On a violation of "output worse than O0 on E_erg" or any run error, the run stops and continues only after review.

## 8. Descriptive
- **Sensitivity to the bootstrap block size (3, 5, 10):** only on the stored rows of this step, without any new run. The hypothesis verdicts stay with block 5.
- 30 simulator seeds are not run.

## 9. Run note
SA tuning is done on the training seeds 100 to 107. If, to stay within a reasonable time, tuning has to be done on a subset of the training slots, that subset is fixed before seeing any result and recorded in `step7_deviations.md`. No tuning is done on the test data.
