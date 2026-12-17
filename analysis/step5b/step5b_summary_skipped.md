# Step 5b summary: real LLM proposer inside the verifier

## Result

**Neither of the two arms was run. So there are no new numbers and no hypothesis was voted on.**

| Arm | Status | Reason |
|---|---|---|
| D-large (`qwen3-235b-a22b`, DashScope) | dropped | `DASHSCOPE_API_KEY` and `DASHSCOPE_BASE_URL` are not defined |
| D-small (`qwen3:4b`, Ollama) | dropped | Ollama is not installed: there is no `ollama` command and `localhost:11434` does not respond |

- **Hypotheses:** H-5D1 and H-5D2 are "not run", neither confirmed nor rejected. The "added value of the LLM" (L1 − C1 and L1 − M3) cannot be measured with these data.
- **Calls:** zero LLM calls and zero network calls. So there are also no errors, tokens or cost.
- **Plan:** the exact prompt text, settings, subset, caps and hypotheses were registered in `step5b_plan.md` before anything else. If one of the two arms becomes available, the same plan is run unchanged.

## Files

- `step5b_results.json`: the dropped status of both arms.
- `paper_numbers_v2.json` and `paper_tables_v2.md`: copies of the step-5 files, with a note about step 5b. They contain no new numbers and the step-5 files are untouched.
- The per-frame CSV and the call log were not created, because no run was made.

## Checks

- Hashes of the 972 authors' files: 0 changed, 0 removed, 0 added.
- Secret search in `analysis/step5b/`: nothing found.

## Deviations

None. Dropping both arms is the behaviour that the plan required for this case.
