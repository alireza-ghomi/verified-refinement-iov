Edited for publication on 24 Nov 2026: wording that named who approved or carried out each step, or the working environment, was made impersonal. Hypotheses, decision rules, methods, numbers and the recorded deviations themselves are unchanged.

# Step 5b summary: real LLM proposer inside the verifier (arm D-large)

**Model:** `qwen/qwen3-235b-a22b-2507` through OpenRouter, with the pinned provider DeepInfra. **This is not the exact model of the paper (`qwen3-235b-a22b`).** The original model was retired on OpenRouter on 9 October 2026. This applies to all tables in this file.

## Setting

- **Frames:** the 100 authors' frames. LS decision, internal evaluator E_erg, headline number on the independent evaluator K20000.
- **Budget and pipeline:** B=10 evaluations. The M5O3e of step 5: M2 with the warm LP inside the search, the O chain with B_off=200 at the end, and M0 as a candidate.
- **D-small** was dropped, because Ollama is not installed.

## Main table (mean of 100 frames)

| Method | Success % independent | Success % E_erg | Delay | J | Energy | Decision time median / 95th percentile (s) | LLM calls | Tokens (input / output) | Errors |
|---|---|---|---|---|---|---|---|---|---|
| O0 (=M0) | 90.65 | 90.74 | 29.61 | 35.70 | 1163 | 0.013 / 0.015 | — | — | — |
| O3 | 94.50 | 94.56 | 27.06 | 30.42 | 1212 | 0.135 / 0.150 | — | — | — |
| M3 (rule-based, with verifier) | 94.91 | 94.98 | 27.13 | 30.24 | 1209 | 0.32 / 0.37 | — | — | — |
| C1 (random, 5 seeds, with verifier) | 94.79 | 94.87 | 27.01 | 30.29 | 1212 | 0.32 / 0.37 | — | — | — |
| **L1 (LLM, with verifier)** | **94.83** | 95.02 | 27.19 | 30.39 | 1207 | **12.2 / 20.6** | 200 | 393,566 / 44,211 | 0 |
| L2 (the same LLM proposals, without verifier) | 94.64 | 94.70 | 27.33 | 30.42 | 1202 | 11.9 / 20.3 | (from L1) | — | — |
| L0 (the authors' LLM layer, run again) | 90.04 | 90.05 | 29.78 | 35.30 | 1167 | 19.1 / 40.9 | 96 | 904,848 / 79,422 | 0 |

- **Cost:** the total cost reported by OpenRouter was 0.06 dollars for L1 and 0.13 dollars for L0. Together 296 calls, far below the cap of 2000 calls and 20 dollars.
- **Returned model and provider:** in all calls `qwen/qwen3-235b-a22b-2507` and DeepInfra.
- **thinking:** the provider's default mode was used. No response had a reasoning block, and it was not necessary to send `enable_thinking = False`.
- **Errors:** no call failed, so the 5% stop rule was not triggered.
- **L0:** in 4 frames no call was made because, as in the authors' code, there was neither a failed vehicle nor a rich vehicle.

## Hypothesis verdicts (family D, Holm, independent evaluator)

| Hypothesis / comparison | Difference (pp) | 95% CI | Holm | Verdict (independent) | Verdict (E_erg) |
|---|---|---|---|---|---|
| H-5D1: L1 ≥ C1 − 0.2 | +0.05 | [−0.18, +0.28] | 0.0026 | **confirmed** | confirmed |
| H-5D2: L1 > L2 | +0.20 | [−0.09, +0.49] | 0.17 | **inconclusive** | inconclusive |
| L1 − C1 (added value of the LLM over random) | +0.05 | [−0.18, +0.28] | — | descriptive | +0.15 [−0.03, +0.32] |
| L1 − M3 (added value of the LLM over the rule) | −0.08 | [−0.40, +0.23] | — | descriptive | +0.03 [−0.21, +0.28] |
| L1 − O0 | +4.19 | [+3.72, +4.63] | — | descriptive | +4.28 |
| **L0 − O0** (the authors' layer with the updated model) | **−0.60** | [−0.99, −0.19] | — | descriptive | −0.69 [−1.12, −0.25] |

**Plain reading:**

1. **The added value of the LLM inside the verifier is almost zero.**
   - L1 is not worse than the random proposer (H-5D1 confirmed), but it is not better either: +0.05 pp, below the 0.2 noise threshold.
   - L1 is also equal to the M3 rule (−0.08).
   - Almost all of the gain of L1 over O0 (+4.2) comes from the verifier and the queue-aware offloading, not from the LLM itself.
2. **The acceptance rate is also the same.** Per evaluation 17.4% for the LLM, 17.4% for random and 15.5% for M3. The LLM gave only 3.7% invalid actions.
3. **H-5D2 is inconclusive.** Removing the verifier from the LLM proposals cost only 0.2 pp and the CI contains zero. The reason is that most LLM proposals were power increases, which carry little risk in this model, and the O chain afterwards also repairs part of the damage.
4. **The M1 finding was replicated with the updated model.**
   - L0 (the authors' prompt, examples, parsing and rules, without `fallback_optimizer`) lowers success relative to O0 by 0.60 pp, with CI [−0.99, −0.19].
   - The original M1 from the authors' stored outputs was −0.82 (independent) and −0.88 (E_erg).
   - Both the sign is the same and the size is close: the authors' LLM layer without a verifier harms the result.
5. **The LLM does not fit in the 1-s slot.**
   - The decision time of L1 has a median of 12.2 and a 95th percentile of 20.6 s, and was ≤ 1 s in no frame.
   - The time of L0 has a median of 19.1 s.
   - The latency of each call had a median of 5.8 and a 95th percentile of 10.2 s (for L0, with a longer prompt, 19.4 and 41.0 s).
   - C1 and M3 give the same quality in about 0.3 s.

## Deviations

All are recorded in `step5b_deviations.md`:
- **OpenRouter instead of DashScope**, with the pinned provider DeepInfra and model 2507.
- **Where the variables are read from:** from the Windows user-level environment store, because the process had started before `setx`.
- **Details of the search round and the definition of L2**, which the plan did not specify, were fixed before the run.
- **Arm L0** was added after the plan, and was run at the same time as the main arm.

## Files

- `step5b_results.json`, `step5b_per_frame.csv`.
- `step5b_llm_calls.jsonl` and `step5b_l0_calls.jsonl`: log of every call (latency, tokens, cost, model, provider and response text), without the key.
- `step5b_meta.json` and `step5b_l0_meta.json`.
- `paper_numbers_v2.json` and `paper_tables_v2.md`: the step-5 numbers plus the new numbers. The step-5 files are untouched.
- Code: `step5b_run.py`, `step5b_l0.py`, `step5b_stats.py`.
- `step5b_summary_skipped.md`: the earlier summary, from the time when no arm was available.
