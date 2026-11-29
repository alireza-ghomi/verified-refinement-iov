Translated from the Persian record as edited for publication (see the note below); the translation does not change the content.

Edited for publication on 24 Nov 2026: wording that named who approved or carried out each step was made impersonal. Hypotheses, decision rules, methods, numbers and the recorded deviations themselves are unchanged.

# Deviations of step 7

Approved plan: `step7_plan.md` (approved 23 November 2026, finalized at 19:03 before any run).

1. **No substantive deviation occurred.** SA tuning was done on all 800 slots of the training seeds 100 to 107, so the subsetting of item 9 was not needed. Tabu and the 30 seeds were not run, by project decision. The block-size sensitivity was computed only on these stored rows and had no new run.
2. **Details that the plan did not specify** (fixed before seeing any result):
   - In R-off and SA, a draw that gives an invalid move (zero source share) uses one unit of the budget of 200. This is stricter and keeps the budget equal for all methods.
   - The SA energy is `1000×failures + J`, but the output is always updated under the common acceptance rule, so the guarantee of "not becoming worse than O0" holds.
   - Random seed: `[load, frame, 700+k]` on the frames and `[seed, load, slot, 700+k]` on the simulator, with k from 0 to 4.
3. **O3-from-O0 is deterministic**, so it was run once and has no repeats. O0 likewise.
4. **The run was single-process** and the times are real: tuning 572 s, published frames 368 s, simulator 2953 s.
5. **No API or network was called.** The hashes of the 972 authors' files were unchanged at the end and the key search in `step7/` found nothing.
