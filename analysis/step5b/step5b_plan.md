Translated from the original Persian record; content unchanged.

# Registered plan of step 5b: real LLM proposer inside the verifier

This file was written before any run. The initial specification of step 5b and the code of steps 4 and 5 have been read. Any change after this is recorded as a deviation.

## Availability (checked on 2026-11-07, before this plan was written)

- **D-large:** `DASHSCOPE_API_KEY` and `DASHSCOPE_BASE_URL` are not defined, so per the initial specification it is **dropped**.
- **D-small:** Ollama is not installed (there is no `ollama` command and `localhost:11434` does not respond), so per the initial specification it is **dropped**.
- **Result:** no LLM or network call is made. The rest of this plan is registered for a later run and is not executed until one of the two arms becomes available.

## Secrets

- The key is read only from `DASHSCOPE_API_KEY` and the address only from `DASHSCOPE_BASE_URL`. Neither is printed, logged or saved, and neither appears on the command line.
- No key from the authors' files is used.
- Network calls are made only from the main process.

## Arms

- **D-small:** Ollama with `qwen3:4b`, CPU only.
  - temperature 0.7, `num_predict = 1024`, `format = "json"`.
  - thinking is turned off by appending `/no_think` to the user message.
  - Time cap 6 hours. If the estimate is longer, the subset is used.
- **D-large:** `qwen3-235b-a22b` on the OpenAI-compatible endpoint `DASHSCOPE_BASE_URL`.
  - temperature 0.7, `max_tokens = 4096`, thinking in the provider's default mode (recorded).
  - Cap of 2000 calls or 20 dollars.

**Subset:** the even frames of each load (0, 2, …, 18) = 50 frames, the same subset as Part C of step 5.

## Proposer

The input of the proposer is the structured summary of the thesis, with this fixed text:

```
System: You refine the radio-resource allocation of a multi-UAV vehicular network. Every proposal is checked by an exact evaluator; only improvements are kept.
User: Frame summary (JSON):
{"failed": [{"veh": i, "delay_s": d, "dominant_term": "transmission|queue|local", "links": {"v2i": {"rbs": n, "power_dbm": p}, "v2u": {"uav": u, "rbs": n, "power_dbm": p}}}, ...],
 "rich": [{"veh": j, "delay_s": d, "links": {...}}, ...]}
Return JSON {"actions": [...]} with at most 5 actions. Allowed actions:
{"type":"transfer_rb","from_veh":i,"from_link":"v2i|v2u","to_veh":j,"to_link":"v2i|v2u"}   (the source keeps at least 1 RB)
{"type":"update_power","veh":i,"link":"v2i|v2u","delta_db":3 or -3}   (power stays in [9, 23] dBm)
/no_think   (D-small only)
```

- **Mapping to the action space of M5 (`step2_run`):**
  - `transfer_rb` → `("rb", src, rb, dst)`. The chosen RB follows the M3 rule: the lowest loss for the destination link.
  - `update_power` → `("power", link, veh, p ± 3)`.
- **Invalid action:** an invalid or unreadable action is removed before evaluation, uses no budget and is counted.
- **Error:** an API or model error is retried once. If it fails again, "LLM error" is recorded and the work continues with the current state. No substitute (rule-based proposer or `fallback_optimizer`) is used.

## Runs

All under LS and E_erg, with B = 10 evaluations per frame. The pipeline is the M5O3e of step 5: M2 with the warm LP inside the search, the O chain once with B_off=200 at the end, and M0 as a candidate.

- **L1:** LLM proposals with the verifier. Each round one call and at most 5 actions; the best accepted one is applied, as in `verified_search`.
- **L2:** the same proposals as L1 are applied without checking, and then O3.
- **Controls:** C1 (random proposer, 5 seeds), M3 (rule-based), O3 and O0, with the same pipeline and budget.

## Hypotheses (family D, Holm, independent evaluator K20000)

- **H-5D1:** L1 ≥ C1 − 0.2. One-sided. Confirmed when Holm < 0.05 and the one-sided lower bound > −0.2.
- **H-5D2:** L1 > L2. Confirmed when Holm < 0.05 and the one-sided lower bound > 0.
- **Reports:** L1 − C1 and L1 − M3 two-sided with 95% CI, acceptance rate, rate of invalid actions, and the decision time including LLM latency (median and 95th percentile).
