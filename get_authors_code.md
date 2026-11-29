# Getting the authors' code (not redistributed here)

- Repository: https://github.com/qiongwu86/Joint-Optimization-of-Trajectory-Cotrol-RA-and-Task-Offloading-for-Multi-UAV-Assisted-IoV
- Commit: `d5714d2cb44c8e4a4797b313f9f0cd18e72d7a41`, read from the comment of the GitHub archive that was analysed. It was not checked against a git clone.
- The authors' files contain a hard-coded API key. Do not use it. It is not in this package.

```bash
git clone https://github.com/qiongwu86/Joint-Optimization-of-Trajectory-Cotrol-RA-and-Task-Offloading-for-Multi-UAV-Assisted-IoV.git repo2
git -C repo2 checkout d5714d2cb44c8e4a4797b313f9f0cd18e72d7a41
mkdir -p paper_code
git -C repo2 archive --prefix=Joint-Optimization-of-Trajectory-Cotrol-RA-and-Task-Offloading-for-Multi-UAV-Assisted-IoV-master/ HEAD | tar -x -C paper_code
```

```bash
cd analysis && python manifest_authors.py check ../authors_hashes.json
```

## The one file this package cannot ship

`analysis/step6/step6_audit.py` imports `authors_eval_copy.py`, which is **not in this package**: it reproduces about fifty lines
of the authors' own glue code, and their repository carries no licence, so it is not ours to redistribute. Nothing else here
copies their code; every other script imports their modules from `paper_code/` at run time.

To run the step-6 audit, write that file yourself from their repository. It is one function, `authors_metrics(frame)`, that
repeats what `LLM_Optimization_Loop.main` does for a single stored frame (their lines 679-768), with one change of ours:

1. Read `task_loads`, `detailed_allocation`, `power_matrix`, `v2i_abs`, `v2i_fast_fading`, `v2u_path_loss`,
   `v2u_fast_fading` and `v2u_connection_matrix` from the frame.
2. Build the V2I and V2U rates exactly as their main loop does, with `V2Ichannels` and `V2UChannel` from `test_channal.py`,
   keeping their sign convention for the fast fading and their division by `N_TIMESLOTS`.
3. Call their `TaskAllocationOptimizer` with the frame's logged `Qi` and `Qu`.
4. Call their `calculate_real_delay_energy` with the resulting `gamma_l`, `gamma_i`, `gamma_u`.
5. **Our only change:** return `per_vehicle_delay` unrounded. Their line 774 rounds it to one decimal before storing, which is
   what Appendix A of the paper is about. Do not apply that rounding.
6. Return `per_vehicle_delay`, `total_delay` and `total_energy`.

Their printing is noisy, so wrap the imports and the calls in `contextlib.redirect_stdout`.

The stored outputs of the audit (`analysis/step6/step6_audit.json`, `audit_walkthrough*.json`, `audit_inputs.json`) are in this
package, so the audit's numbers can be read without re-running it.

`analysis/step2/step2_run.py` contains `fifo_times`, our own implementation of the queue arithmetic their evaluator performs
internally (their lines 55-128), written so that the per-vehicle queueing delays can be read out. It is not a copy of their code;
an assertion in the same file checks that it agrees with their function to within 1e-9.
