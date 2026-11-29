Translated from the original Persian record; content unchanged.

# Registered plan of step 6c (before the run)

Date: 2026-11-15

## Goal
Arms L0 (the authors' LLM layer) and L1 (LLM inside the verifier) of step 5b are run twice more (repeats 2 and 3) on the same 100 authors' frames, to see whether the result of step 5b (L1 ≈ C1, L0 − O0) depends on the randomness of the LLM responses (temperature 0.7, no seed).

## Settings (without any change relative to 5b)
- The same code: `step5b_run.main` and `step5b_l0.main` are imported and called without change; only the output folder (the module's `HERE`) is changed to `step6c/repN/`.
- The same prompt, the same model `qwen/qwen3-235b-a22b-2507`, the pinned provider DeepInfra with `allow_fallbacks: false`, temperature 0.7, max_tokens 4096, budget B=10, at most 4 calls per frame, the O chain with B_off=200.
- The key, URL, model and provider are read only from the environment variables LLM_API_KEY / LLM_BASE_URL / LLM_MODEL / LLM_PROVIDER (as in 5b, with the user registry as backup). They are never printed, logged or saved.
- All network calls in one main process.
- Because `step5b_run.main` runs the whole pipeline, O0, O3, L2, C1 (5 seeds) and M3 are also rebuilt. These are deterministic and must be identical to 5b (the identity check is reported).
- Repeat 1 = the data of step 5b (not run again).

## Caps and stop rule
- Cap for the whole of step 6c: 1000 calls (each attempt is one call) or 3 dollars. Before each arm, the caps `CAP_CALLS` / `CAP_USD` are set to the remaining budget.
- If more than 5% of the calls fail, that arm is stopped (the 5b rule); the provider is not changed. No silent substitute (rule-based proposer or fallback_optimizer) is used.
- Estimate: each repeat about 300 calls and 0.2 dollars.

## Analysis
- For each repeat (1, 2, 3) and for the mean of the three repeats (the mean of each frame over the repeats, then the paired comparison): L0 − O0 and L1 − C1 on K20000 (headline) and E_erg, with a 95% CI from the circular block bootstrap (block 5 × 10,000 within load) and the two-sided Wilcoxon p; the same functions as in 5b.
- C1 = the mean of the 5 random seeds of step 5b (deterministic, identical in each repeat).
- Spread between repeats: minimum, maximum, range and standard deviation of the means; and the mean standard deviation of each frame over the repeats.
- Interpretation rule: if the range between repeats is < 0.2 pp, "stable"; if the sign or the 5b verdict (L1 − C1 within noise) does not change in any repeat, "the 5b result is reproducible". A difference < 0.2 is noise, < 0.5 "practically negligible".
- No new hypothesis test; all are descriptive.

## End
- `step6c_summary.md` (Persian), `step6c_results.json`, `paper_tables_v5.md` (= v4 + new rows), check of the hashes of 972 files and key search.
