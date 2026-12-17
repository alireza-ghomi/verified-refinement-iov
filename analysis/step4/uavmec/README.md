# Verifier-guided LLM refinement for multi-UAV-assisted IoV (research code)

Re-implementation of the system model of Ji et al., *Joint Optimization of Trajectory Control,
Resource Allocation, and Task Offloading for Multi-UAV-Assisted IoV* (arXiv:2605.04436), plus
the extension proposed here: a **proposer–verifier** loop in which an LLM (or any proposer)
suggests resource edits and an exact evaluator accepts only edits that decrease the objective.

> Written from the paper's equations without access to the authors' code. Requirements:
> Python ≥ 3.10, numpy, scipy, matplotlib (no deep-learning framework needed).

## Layout

| path | content |
|---|---|
| `uavmec/config.py` | all parameters (Table I of the paper; extra constants marked `[assumed]`) |
| `uavmec/env.py` | road-grid mobility, task generation, V2I / G2A channels, UAV association |
| `uavmec/trajectory.py` | sequential distributed UAV trajectory planning, exact reformulation of SOCP (48) |
| `uavmec/alloc.py` | RB / power allocation, SINR with inter-cell interference, DRL action mapping, edit actions + constraint checker |
| `uavmec/evaluate.py` | deterministic evaluator J(A): offloading LP (60) + FIFO queue simulation |
| `uavmec/ddpg.py` | DDPG in numpy (flat and parameter-shared / Deep-Sets critic) |
| `uavmec/refine.py` | proposers (rule-based, noisy) and the `unverified` / `batch` / `greedy` schemes |
| `uavmec/llm_proposer.py` | LLM proposer for any OpenAI-compatible endpoint (Qwen, DeepSeek, vLLM, Ollama) |
| `scripts/gen_episodes.py` | pre-generate slot states (all methods see identical realisations) |
| `scripts/train_ddpg.py` | train the DDPG scheduler (`orthogonal` or `reuse`) |
| `scripts/run_experiments.py` | experiments E1 (main), E2 (proposer noise), E3 (budget) |
| `scripts/run_llm.py` | evaluate a real LLM as proposer (needs an API key) |
| `scripts/make_figs.py` | figures and `results/summary.json` with 95 % confidence intervals |
| `tests/test_core.py` | correctness tests (validity, interference, Proposition 1, determinism, parser) |

## Reproduce

```bash
python3 scripts/gen_episodes.py          # ~1 min, 90 episodes x 20 slots
python3 scripts/train_ddpg.py orthogonal  # ~5 min each on 1 CPU core
python3 scripts/train_ddpg.py reuse
python3 scripts/run_experiments.py        # main + noise + budget (~1 h on 2 cores)
python3 scripts/make_figs.py
python3 tests/test_core.py
```

## Running a real LLM as the proposer

```bash
export LLM_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1   # or your vLLM / Ollama URL
export LLM_API_KEY=sk-...
export LLM_MODEL=qwen3-235b-a22b      # also try a small model, e.g. qwen2.5-7b-instruct
python3 scripts/run_llm.py --mode reuse --load 45 --seeds 0 1 2 --slots 10 --scheme greedy
```
The script logs per-call latency and token counts, which are needed for the real-time analysis.

## Differences from the original paper (deliberate)

1. **SNR uses received power.** Eq. (20) of the paper places the transmit power in the SNR,
   which removes the G2A path loss; here the received power (path loss + Rician fading) is used.
2. **Capacity constraint of the BS** uses the BS offloading fraction (Eq. (27) writes the local fraction).
3. **Queue delays** in the LP are estimated by a fixed-point loop on the simulated FIFO queues
   (the paper uses historical averages); the objective reported is always the *simulated* one.
4. **`reclaim` action.** The paper requires a source link to keep ≥ 1 RB; links that carry no
   offloaded traffic may here give up their last RB (they are idle).
5. **DDPG** uses a parameter-shared actor and a permutation-invariant critic with zero discount,
   because slots are independent decisions (no task carries over), i.e. a contextual bandit.
6. **Spectrum reuse mode** (`spectrum="reuse"`): G2A RBs are reused by all UAV cells, creating
   co-channel interference, so transmit power genuinely matters (in the paper's orthogonal model
   the power trade-off is nearly trivial).
