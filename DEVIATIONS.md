Translated from the Persian record as edited for publication (see the note below); the translation does not change the content.

Edited for publication on 24 Nov 2026: wording that named who approved or carried out each step, or the working environment, was made impersonal. Hypotheses, decision rules, methods, numbers and the recorded deviations themselves are unchanged.

# Record of deviations

## Summary

1. **L0 was not in the analysis plan.** The reference-LLM-loop arm L0 was added after the first L1 rows had been seen and before L0
   itself was run, so it is reported as descriptive (step-5b deviation file, item 6; audit item 4 below).
2. **The 5% stop rule was not followed.** L0 in repeats 2 and 3 and L1 in repeat 3 were each stopped twice when more than 5% of the
   calls failed, and were then run again from the start instead of staying stopped. With the rule applied strictly, only L1 repeat 2
   is a complete new repeat; 217 attempts are in the discarded runs (step-6c deviation file, items 3, 5, 6 and 10; audit item 6).
3. **A guard was added to L0.** An LLM action with `"to_uav": null` produced an allocation that could not be evaluated; a guard that
   keeps the DRL allocation was added without prior approval. It was triggered in 2 frames: repeat 2 L30 f1 and repeat 3 L50 f10
   (step-6c deviation file, items 4 and 8).
4. **Six frames were completed later.** In repeat 3 of L0, six frames (load 50, f12 to f16 and f19) were lost to the API key limit and
   were run on 22 November after the limit was raised; this moved repeat 3 by 0.06 (K20000) and 0.07 (E_erg) pp and the pooled result
   by 0.003 and 0.004 pp (step-6c deviation file, items 7 and 9).
5. **Two truncated provider responses were counted as successful.** In repeat 3 of L0 (L30 f10 and f16) the response had
   `finish_reason=error` and incomplete JSON; zero actions were applied and the DRL allocation stayed. The main number did not change
   (step-6c deviation file, item 11).
6. **Some hypotheses had known answers before they were tested.** H-6bA had been answered on the published frames and on the simulator
   test seeds by step 6, and H-6bC on the published frames by step 4 (audit item 5). The step-7 plan also records that the results of
   O0, O3, B2′ and M5O3@1s had been seen (`step7_plan.md`, section 0).
7. **Stored times of the cut methods are capped.** The stored decision times of M5O3@1s and M5O3+@1s are capped at the 1.0-s budget,
   because the search is cut at 1 s (step 6, item 5). The uncapped time was measured separately; the script and its output are in
   `analysis/step6b/timing_uncapped/` (a re-run on 29 November 2026, because the output of the first measurement was not kept).

Compiled on 2026-11-23 22:04 +0330. This file is a compilation made after all experiments. It is not a contemporaneous log.

- Steps 5b and 6c have their own deviation files: `analysis/step5b/step5b_deviations.md`, `analysis/step6c/step6c_deviations.md`, `analysis/step7/step7_deviations.md`.
  The step-6c file was corrected in place on 22 November 2026; its corrections are marked.
- Steps 2, 3, 4, 5, 6 and 6b recorded deviations in their summaries, written after the runs. Those sections are copied
  below without edits (in Persian, as written).
- Steps 1 and 2 had no analysis plan and are exploratory.
- Step 7 was run after its plan had been approved and frozen; its deviation file records that nothing departed from it.
- The last section lists problems found later, in the audit of 22 November 2026.

## Step 2 (from `analysis/step2/step2_summary.md`)

1. **M4, free RB:** in none of the 200 frames (before and after) is there a free RB; all 110 resources (2 slots × 55 RBs) are allocated. So a literal execution of the initial specification would do nothing. Instead, all RBs are released and links, in order of their vehicle's worst delay and keeping each link's RB count, take the lowest-loss RB that remains.
2. **Meaning of "lowest loss":** the authors' code adds the fading value to the loss (`test_channal.py:535` and `:647`), while it defines it as `20·log10|h|`. So physically its sign looks inverted. The usage of the evaluator was followed and the smallest numerical value was chosen.
3. **M3, rich vehicle:** the initial specification says "≥2 RB" and the authors' code has `>2` (`LLM_Optimization_Loop.py:264`). The initial specification was implemented, with the added condition that the source link must keep at least one RB (as in `apply_actions`, line 482). The reason is that a V2U link with zero rate has zero cost in the LP and the evaluator also gives it zero transmission time; without this condition the verifier would accept such a loophole as an improvement. This condition holds in M3, M5, M6 and C1.
4. **M3, bottleneck link:** the offloading link with the larger total time. If local computation is the bottleneck, the same link is the target, because only this way can the local load be reduced.
5. **M3, details not specified in the initial specification:** power increase step 3 dB with a cap of 23 and a floor of 9 (as in `apply_actions`). Order of proposals: first the power of each failed vehicle, then its best donor, then the second. Each round has 5 proposals. A round that accepts no proposal continues on the same state with the next proposals. These values were chosen before seeing the results and were not tuned afterwards.
6. **Definition of the budget:** only evaluations of proposals are counted; the evaluation of the starting point is not counted. In M5 and M6 the M4 run uses one unit.
7. **M2:** an initial LP with the logged Qi/Qu and then 5 undamped updates (at most 6 LPs). If Q does not change, the loop stops early. Qu is the largest UAV queue of that vehicle. The authors' LP adds Q to T even with γ=0 (`TaskAllocation.py:111` and `:123`), and this was not changed. Winning iteration over 100 frames: {"0": 9, "1": 25, "2": 15, "3": 16, "4": 16, "5": 19} (iteration 0 is M0 itself).
8. **C1:** half-and-half probability of an RB transfer or a power change. The source is any link with ≥2 RBs, the destination any valid link of a loaded vehicle, power uniform in [9, 23]. It was run with 5 seeds and the value per frame is the mean over seeds, which reduces the variance of C1 relative to a single run. C1 is not limited to failed vehicles and can lower J even in a frame without failures, whereas M3 does nothing there.
9. **C2:** all proposals that M3 evaluated with the same B are applied in order and invalid ones are rejected. These proposals were generated on the verified path of M3, so they are not a control fully separate from the verifier. Because applying them all together may exaggerate the harm, **C2top** was added as well: in each round only the first proposal, without verification.
10. **Stale channel:** only the fast fading of V2I and V2U is taken from the previous frame of the same vehicle index; path loss, shadowing, load and association are those of the current frame. Proposal and acceptance are both done with the stale channel. The final evaluation is E, i.e. the LP is solved again with the true rate; the stricter case is given in the "γ also stale" column. The fresh-versus-stale comparison is only on frames 1 to 19.
11. **Statistics:** circular moving-block bootstrap with blocks of 5 frames and 10,000 resamples, percentile interval. Resampling is done within each load, because the loads are separate runs and share no channel (`step2_audit.json`). The first version used non-circular blocks; after seeing the first output it was changed, because edge frames were under-weighted and the intervals were sometimes asymmetric about the mean. The conclusions did not change with this change, and the point estimates stayed the same.
12. **Wilcoxon and Holm:** zero differences are dropped and p is not adjusted for temporal dependence, so it is slightly optimistic. The lag-1 autocorrelation of J for M0 is between -0.42 and 0.43. Where the CI excludes zero but Holm is not significant (such as the success of M2 or of stale M5), it was not counted as significant. Holm is reported at two levels: the family of metric, reference and scope, and all 1680 tests.
13. **Time:** measured with 4 concurrent single-threaded processes on 8 logical cores, so absolute times are slightly higher than for a run alone. The Python code is not optimized and each LP is built from scratch; the comparison of times is only relative.
14. **Scope of the data:** only the authors' stored frames were used. These frames have fixed UAV trajectories and DRL allocations; torch is not installed in this environment and the simulator and DRL were not run. The DRL allocation looks almost random with respect to fading (the mean fading of the selected RBs is almost equal to the overall mean, `step2_audit.json`); this favours M4.

## Step 3 (from `analysis/step3/step3_summary.md`)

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

## Step 4 (from `analysis/step4/step4_summary.md`)

1. **Part B: warm LP and fallback to the cold LP.** The first run of Part B stopped after 6 of 50 jobs, because the warm HiGHS returned status "Unknown". For the continuation run, whenever the warm LP fails the model is rebuilt and the same LP is solved with the cold solver. The results of the first 6 jobs stayed unchanged.
2. **`authors_like`, one RB per link:** each loaded link gets one RB unit before the rest are divided. This was not in the plan. Reason: the authors' data have no empty loaded link, and an empty link opens the zero-rate loophole of the LP.
3. **The best method of Part A** under the registered rule became M5O3_B30, and the V2V of Parts A and B was run on it.
4. **Timing:** single-process timing of 25 frames was not done for all methods (run interrupted: insufficient resources). Only the fast version of the best method was run alone.
5. **What `authors_like` takes from the authors:** the spectrum and the 110 resources, the channel formulas and sign, the LP, the FIFO evaluator, historical Qi/Qu (mean of the authors' data for each load and task level) and the power range [9, 23].
6. **Remaining differences of the simulator from the authors' code:** mobility (three-street grid 50/150/250, turn probability 0.5, entry from the opposite edge), task generation (equal probabilities and adjustment until the load is reached), UAV trajectory planning (the simulator's SOCP), the way the association cost is normalized, the simulator's AR(1) shadowing, and the DDPG structure (shared actor, no discount). The direction and speed of vehicles in V2V were taken exactly from the simulator.
7. **Independent evaluation:** it is "frozen", i.e. the offloading fractions stay fixed (this was registered in the plan). For the LP methods, the "LP solved again" version is in `step4_results.json`.

## Step 5 (from `analysis/step5/step5_summary.md`)

1. **Identity of O3 with step 4:** before the run it was checked that the generalized O3 of step 5 is identical to the O3 of step 4. Its condition is a fresh LP model for each run; a warm model left over from the previous run gives another vertex. So in Parts A and E each method builds its own LP model and that time counts as part of the method's time.
2. **"M5O3 at T":** it is the warm version of M5O3_B30 (O3 inside each candidate) cut at time T, as registered in advance. In Part E the search is really cut at 1 s.
3. **H-5A1 was voted on as defined in the registered form:** the smallest budget with 95th percentile ≤ 1 s. This budget (25) is the smallest value of the grid; rejecting the hypothesis means the budget should not be cut this far.
4. **References:** the reference M5_B30 was run again with the cold code of step 4 in a separate process.
5. **Part D** was dropped (no key).

## Step 5b (from `analysis/step5b/step5b_summary.md`)

All are recorded in `step5b_deviations.md`:
- **OpenRouter instead of DashScope**, with the pinned provider DeepInfra and model 2507.
- **Where the variables are read from:** from the Windows user-level environment store, because the process had started before `setx`.
- **Details of the search round and the definition of L2**, which the plan did not specify, were fixed before the run.
- **Arm L0** was added after the plan, and was run at the same time as the main arm.

## Step 6 (from `analysis/step6/step6_summary.md`)

1. **B3:** full enumeration was not possible for any N (15⁶ > 2·10⁶), so MILP was used for both, as registered in the plan. 1 instance with N=6 and 11 instances with N=8 reached the 60-s limit. Their solution is the best found, not a proven optimum.
2. **The B3 instances were light** and had almost no failures. So the comparison is mostly on J. This was not anticipated in the plan and is stated explicitly in the results.
3. **Part D** was stopped because of connection errors under the pre-registered rule. No hypothesis was voted on with it.
4. **B1** with the chosen V became almost the same as O0. No other tuning was done on test data.
5. **Time of the cut methods:** the times of M5O3@1s and M5O3+@1s in the table are capped at 1.0 s, because the search is cut at 1 s.
6. **N=100 in Part C:** because the links were more than 110 units, the registered rule "one unit for each V2I link" was applied.

## Step 6b (from `analysis/step6b/step6b_summary.md`)

1. **The initial specification's assumption about the step-6 B1** ("the queues stayed about zero") was not confirmed by the data. The queues were constant, not zero. The cause of the lack of effect was the small size of the queue term. This was reported and the definition of B1′ stayed as in the initial specification.
2. **B3′ with N=6** did not reach the target "mean ≥ 1 failure for O0". Even with m=1 it was 0.6 on training and 0.36 on test. Under the registered rule m=1 was used.
3. **B2′ (0.1 grid)** has a 95th percentile of 1.12 s on the authors' frames, so per the initial specification version 0.2 was also reported. On the simulator the 95th percentile is 0.79 s.
4. **Part E** was run multi-process, as registered in the plan.

## Found in the audit of 22 November 2026 (after all runs)

1. **Step 3, offloading re-solved on the scoring channel.** The `s3_*` results re-solve the offloading ratios with the rates of the
   evaluator that scores them (step-3 summary, deviation 12). From step 4 on, the decision is frozen. With frozen decisions the stored
   step-4 rows give M5_B30 - O0 = +2.05 pp on K20000 (re-solved: +1.48 pp). The shrinkage of the LS RB/power gain on held-out samples,
   reported as optimism in the step-3 summary, therefore does not occur when decisions are frozen. For the fresh-fading search scored
   on E_erg the frozen gain is +0.70 pp (re-solved: +0.55 pp).
2. **K20000 in step 3.** It was added after the Part 0 audit and before the main step-3 run, for M0, M1 and M5_B30 only. The
   removal-only and wider held-out analysis was added after the results had been seen. K20000 became the headline evaluator, with
   frozen decisions, in the step-4 plan.
3. **Step 2, pilot.** The code was edited after a two-frame pilot and before the full run. There was no plan.
4. **Step 5b, L0.** The arm was added after the first L1 rows had been seen and before L0 ran. It is logged in the step-5b deviation
   file and is not in the plan. The client code was edited while L1 was running (a `system` argument for L0); the default, and so the
   behavior of L1, is the same.
5. **Step 6b, hypotheses with known answers.** H-6bA had been answered on the published frames and on the simulator test seeds by
   step 6 (with B1). H-6bC had been answered on the published frames by step 4. O1 and O2 had not been run on the simulator test
   seeds before step 6b.
6. **Step 6c.** Aborted arms were rerun against the stop rule, a guard was added to L0, six frames were completed later, and two
   truncated responses were counted as successful calls. See the step-6c deviation file.
7. **Acceptance tolerance.** The code requires J_new < J - 1e-9 (`J_TOL` in `step2/step2_run.py`), not a zero tolerance.
8. **Two different M5O3 searches.** `M5O3_B30` runs the O chain inside every RB/power candidate. `M5O3e_*` runs the RB/power search
   with M2 inside and the O chain once at the end, so its `off` budget is per frame, not per candidate.
