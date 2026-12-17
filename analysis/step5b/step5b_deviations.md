Translated from the Persian record as edited for publication (see the note below); the translation does not change the content.

Edited for publication on 24 Nov 2026: wording that named who approved or carried out each step was made impersonal. Hypotheses, decision rules, methods, numbers and the recorded deviations themselves are unchanged.

# Deviations of step 5b from `step5b_plan.md`

This list was written before the run.

1. **D-large provider:** by project decision, D-large uses OpenRouter instead of DashScope.
   - **Model:** `qwen/qwen3-235b-a22b-2507`, not the exact model of the paper (`qwen3-235b-a22b`). The original model was retired on OpenRouter on 9 October 2026.
   - **Pinned provider:** the provider is fixed for the whole run with `provider.order = [LLM_PROVIDER]` and `allow_fallbacks = false`. The provider and the exact model string that the API returns are recorded.
   - **Variables:** the key, address, model and provider are read only from `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL` and `LLM_PROVIDER`.
2. **Where the variables are read from:** the shell was opened before `setx`, so these variables are not in the process environment. The script reads them from the Windows user environment store (`HKCU\Environment`). No value is printed, logged or saved.
3. **thinking:** the provider's default mode is used. Version 2507 of the model is an instruct model and has no thinking block. If a call is rejected because of thinking, `enable_thinking = False` is used and recorded.
4. **Stop rule:** if more than 5% of the calls fail (after at least 20 calls), the arm is stopped and the provider is not changed. The caps are those of the plan: 2000 calls or 20 dollars, based on the cost that OpenRouter reports in `usage.cost`.
5. **Details that the plan did not specify** (fixed before seeing any result):
   - **Search round:** each round in L1 is one call. The search stops when the budget of 10 evaluations is used up, or a round accepts nothing (the early stop of M5O3e), or it reaches the cap of 4 calls per frame. The cap of 4 is there so that the search does not run forever if the model returns only invalid actions in a row.
   - **L2:** all valid actions that the LLM proposed in L1 are applied without any check and in the order proposed (an action that is no longer valid is rejected), and then the O chain. This is like C2 of the earlier steps and needs no new call.
   - **Controls:** C1 and M3 have the same pipeline as L1: B=10, M2 with the warm LP inside the search, early stop, the O chain with B_off=200 at the end, and M0 as a candidate.
   - **Run:** everything runs in the main process, one after another, on 100 frames, because network calls are allowed only from the main process.
6. **Arm L0 (added after the plan was written):** the authors' LLM layer is run again. Reason: the original model is no longer available, and we want to see whether the finding for M1 (−0.88 pp relative to M0) also holds with the updated model.
   - **The authors' functions, unchanged and through import:** `identify_issues`, `build_llm_prompt` (system prompt, few-shot examples and input format), `parse_llm_response`, `apply_actions` (validity rules) and their LP.
   - **Model call:** from the same OpenRouter and DeepInfra setting, with temperature 0.7 and max_tokens 4096 as the authors.
   - **`fallback_optimizer` is not used:** if a call fails after one retry, the DRL allocation stays and "LLM error" is recorded.
   - **Applying the actions:** without checking for improvement, as the authors do. Evaluation with the single evaluator (LS, E_erg, and the independent K20000).
   - **Caps:** the L0 calls count towards the same cap of 2000 calls and 20 dollars.
   - **Run:** L0 runs at the same time as the main arm, in a separate main process. This raises the time of L1 slightly, because the CPU is shared, but the LLM latency dominates it.
