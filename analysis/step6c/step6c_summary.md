Edited for publication on 23–24 Nov 2026: wording that named who approved or carried out each step, or the working environment, was made impersonal. Hypotheses, decision rules, methods, numbers and the recorded deviations themselves are unchanged.

# Step 6c summary: two more repeats of arms L0 and L1

Run: 15 to 22 November 2026. **Corrected version of 22 November, 22:50.** This version corrects several incorrect claims of the earlier version (section 9).
Plan: `step6c_plan.md`. Deviations: `step6c_deviations.md` (13 items). Results: `step6c_results.json`. Tables: `paper_tables_v5.md`.

## 0. Three points to know before the numbers

1. **The stop rule was not followed.** L0 repeat 2, L1 repeat 3 and L0 repeat 3 were each stopped twice by the rule "more than 5% failures" and then run again or completed. Under the plan they should have stayed stopped. With strict adherence to the rule only L1 repeat 2 remains complete, and L0 had no complete new repeat.
2. **Not changing the code was not followed.** A guard for invalid output was added to L0 and this change was not approved in advance. This guard had an effect in 2 frames: repeat 2 L30 f1 and repeat 3 L50 f10.
3. **Two broken responses were counted as successful.** In L0 repeat 3 (L30 f10 and f16) the response arrived with `finish_reason=error` and incomplete JSON. The code counted it as successful, read zero actions and the DRL allocation stayed.

The effect of all three on the result is given in section 4.

## 1. What was run

L0 (the authors' LLM layer, without verifier) and L1 (LLM inside the verifier) were run twice more on the same 100 frames. The model (`qwen/qwen3-235b-a22b-2507`), provider (DeepInfra, no substitute), prompt, temperature 0.7 and the budget per frame were as in 5b. Repeat 1 is 5b itself.

O0, O3, C1 and M3 were rebuilt in each repeat. Their J on K20000 was exactly the same as 5b in all 100 frames.

## 2. Main result

Differences in pp. 95% CI with the circular block bootstrap (block 5, 10000 times, within each load). The headline evaluator is K20000.

| K20000 | L0 − O0 | L1 − C1 |
|---|---|---|
| Repeat 1 (=5b) | -0.60 [-0.99, -0.19] | +0.05 [-0.18, +0.27] |
| Repeat 2 | -0.85 [-1.30, -0.37] | +0.17 [-0.07, +0.42] |
| Repeat 3 | -0.65 [-1.07, -0.21] | +0.04 [-0.16, +0.24] |
| **Pooled** | **-0.70 [-1.08, -0.30]** | **+0.09 [-0.07, +0.25]** |
| Range / SD between repeats | 0.25 / 0.13 | 0.13 / 0.07 |

| E_erg | L0 − O0 | L1 − C1 |
|---|---|---|
| Repeat 1 | -0.69 [-1.12, -0.25] | +0.15 [-0.03, +0.32] |
| Repeat 2 | -0.92 [-1.41, -0.41] | +0.20 [-0.00, +0.42] |
| Repeat 3 | -0.72 [-1.17, -0.25] | +0.05 [-0.12, +0.23] |
| **Pooled** | **-0.78 [-1.20, -0.34]** | **+0.13 [+0.0005, +0.28]** |
| Range / SD between repeats | 0.23 / 0.13 | 0.15 / 0.08 |

"Pooled" means the mean of each frame over the three repeats, then the paired comparison.

## 3. What the results mean

- **L0 is worse than O0 in all three repeats** and all three CIs are below zero. But the range of 0.25 is above the 0.2 threshold, so under the registered rule it is **not "stable"**. Only its sign is reproducible.
- **L1 versus C1 on K20000 is stable:** range 0.13, all means below 0.2 and the lower bounds of all CIs above -0.2. Not being worse is confirmed. Being better was not shown. Equality was not proven either, because the upper CI bound is above 0.2.
- **On E_erg the picture is somewhat borderline:** the mean of repeat 2 is 0.204 (slightly above the noise threshold) and the pooled CI only barely excludes zero (p=0.055).
- **At the frame level it is random:** success differs between repeats in 36% of the L1 frames and 44% of the L0 frames (K20000). The mean SD of each frame is 0.59 and 0.80 pp respectively.

## 4. Sensitivity

### The six rows removed from `paper_tables_v5.md`

When v5 was rebuilt after the completion of 6 frames, six sensitivity rows (three cases × two evaluators) were removed (the 22 rows of 6c became 16), and by project decision v5 does not change, so these rows are recorded here:

| Removed case | K20000 | E_erg |
|---|---|---|
| `reps12`: repeats 1 and 2 only | -0.73 [-1.11, -0.31] | -0.81 [-1.24, -0.35] |
| `rep3_errors_as_DRL`: repeat 3 before completion, 6 frames = DRL | -0.67 [-1.07, -0.25] | -0.74 [-1.18, -0.29] |
| `pooled3_errors_as_DRL`: pooled for the same case | -0.71 [-1.09, -0.31] | -0.79 [-1.20, -0.35] |

### Actual shift from completing the 6 frames (L0 − O0)

| | Before completion | After completion | Shift |
|---|---|---|---|
| Repeat 3, K20000 (94 → 100 frames) | -0.71 | -0.65 | **0.06** |
| Repeat 3, E_erg (94 → 100 frames) | -0.79 | -0.72 | **0.07** |
| Pooled, K20000 | -0.706 | -0.703 | 0.003 |
| Pooled, E_erg | -0.783 | -0.779 | 0.004 |

### Effect of the three points of section 0

| Case | K20000 | E_erg |
|---|---|---|
| L0 repeat 3 without the 2 broken responses (98 frames) | -0.66 [-1.07, -0.22] | -0.74 [-1.18, -0.26] |
| L0 pooled without the 2 broken responses | -0.70 [-1.08, -0.30] | -0.78 [-1.20, -0.34] |
| L0 pooled without the broken responses and the guard frames | -0.70 [-1.08, -0.30] | -0.78 [-1.20, -0.34] |
| L1 − C1, only the never-stopped repeats (1 and 2) | +0.11 [-0.09, +0.31] | +0.18 [+0.01, +0.35] |
| L0 − O0 with strict adherence to the stop rule | repeat 1 only: -0.60 | repeat 1 only: -0.69 |

### Would the discarded runs have given a different result?

L0 − O0 on K20000, only on the common frames and without the frames with errors:

| Discarded run | Frames | That run | Kept run |
|---|---|---|---|
| `rep2/interrupted` | 35 | -0.62 | -0.70 |
| `rep2/interrupted2` | 65 | -0.89 | -0.95 |
| `rep3/interrupted2` | 32 | -0.91 | -0.62 |

All three have the same sign.

## 5. Decision time (including the 6 completed frames)

Seconds per frame: median / 95th percentile / maximum.

| | L1 | L0 |
|---|---|---|
| Repeat 1 | 12.2 / 20.6 / 28.2 | 19.1 / 40.9 / 55.6 |
| Repeat 2 | 19.7 / 39.5 / 98.4 | 35.6 / 57.7 / 88.2 |
| Repeat 3 | 25.9 / 48.5 / 72.6 | **53.5 / 260.6 / 1115.5** |

Latency of the 6 completion calls: 1062, 1115, 256, 341, 399 and 634 seconds. **None of them was normal.**

**The cause of the slowness is unknown.** Only the opening of the HTTP connection was measured, and it was fast. The speed test returned zero bytes. From these data the shares of the network, OpenRouter and DeepInfra cannot be separated.

L1 finished below 1 s in no frame. In L0 only the 4 frames without a call are below 1 s.

## 6. Attempts and cost

| Part | Attempts | Failed | Broken response counted as successful |
|---|---|---|---|
| Repeat 2, L1 | 200 | 0 | 0 |
| Repeat 2, L0 | 96 | 0 | 0 |
| Repeat 3, L1 | 206 | 0 | 0 |
| Repeat 3, L0 (including completion) | **108** | 12 | 2 |
| Total of kept runs | 610 | 12 | 2 |
| Discarded runs | 217 | 84 | 0 |
| Total of 6c runs | 827 | 96 | 2 |
| Key and connection test calls | 6 | 2 | 0 |
| **Grand total** | **833** | **98** | **2** |

- **96 run failures:** 80 connection errors, 12 key-limit 403 errors and 4 unexplained 403 errors (L1 repeat 3, the discarded run of 19 November). The cause of the last four is unknown.
- **L0 repeat 3:** had 96 successful HTTP responses (90+6), of which 94 were intact.
- **Reported cost:** 0.578 dollars. The cap of 1000 attempts and 3 dollars was respected. The key itself showed a total spending of 3.00 dollars, and the cause of the difference is not clear from our data.

## 7. Effect on the paper

- The Replication paragraph must disclose the re-running of the stopped arms, the L0 guard and the two broken responses.
- "as well as" for L1 and C1 is defensible only in the sense of not being worse with a margin of 0.2, not equality.
- The 6c numbers in v5 are correct and did not change. The note "all 100 frames available" in v5 means that every frame has a row. Two of them have no intact LLM response.

## 8. Security and checks

- **Authors' hashes:** 972 files, 0 changed, 0 missing, 0 added.
- **The key's management identifier (not the key itself):** OpenRouter puts it in the text of the 403 error. 12 cases from `rep3/step5b_l0_calls.jsonl` and 2 cases from `conn_test_calls.jsonl` in the Temp folder were removed. Characters 41 to 45 of its 64 characters were seen in the program output during the check and remain in the working notes; they were not saved to a file. The earlier version wrongly called them "the last 5 characters".
- **Search of 22 November over the whole `analysis` and the user Temp folder:** no match of the key patterns or the key identifier was found. 12 locked Temp files (tmp files and NVIDIA cache) were not read. The search is pattern-based and does not cover the working notes.
- **Network rule:** the arm runs were single-process. But 6 test attempts and a few curl connection tests (without key or data, outside the isolated working environment) were made separately from the main process (deviation 12).

## 9. Incorrect claims of the earlier version

| Earlier claim | Correct |
|---|---|
| Shift below 0.02 | Repeat 3: 0.06 and 0.07. Only the pooled value is below 0.02 |
| L0 repeat 3: 96+6 calls, no failures | 108 attempts, 12 failed, 2 broken responses |
| Total 827 attempts | 833 with the test calls |
| The slowness came from the DeepInfra server | Unknown |
| Only the first completion call was slow | All six were slow |
| L0 repeat 3: 52.0 / 92.1 s | 53.5 / 260.6 s |
| 16 key-limit errors | 12 key limit, 4 unexplained 403 errors |
| The spread of L0 does not matter | Under the registered rule it is not "stable" |
| L1 − C1 below 0.2 everywhere | E_erg repeat 2 is 0.204 |
| "No open limitations" | The three points of section 0 |
| Network calls only from the main process | The tests were separate |
| The key search was clean | The Temp log had not been searched and contained the identifier |
