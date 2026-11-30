# Verification, Not Intelligence: Exact Queue-Aware Evaluation Drives Large Language Model-Assisted Resource Allocation in Multi-UAV Vehicular Networks

Code, analysis plans and stored results for the paper. The analysis re-examines the pipeline of
Ji et al. (arXiv:2605.04436) in steps 1 to 7.

## Requirements

- Python 3.11 and `pip install -r requirements.txt`.
- The authors' code in `paper_code/` (see `get_authors_code.md`).
- Steps 5b and 6c call an LLM API. They read `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL` and `LLM_PROVIDER`
  from the environment. No other step uses the network.

## Folders

| path | contents |
|---|---|
| `PLANS.md` | the seven analysis plans, with hashes and the limits of their dates |
| `DEVIATIONS.md` | every recorded deviation, plus problems found in the later audit |
| `analysis/step1_*` | audit of the stored results (exploratory, no plan) |
| `analysis/step2/` | first comparison of proposers (exploratory, no plan) |
| `analysis/step3/` | ergodic evaluators, held-out check, V2V |
| `analysis/step4/` | queue-aware offloading (O1-O3) and the simulator `uavmec` |
| `analysis/step5/` | budgets, anytime curve, energy cap |
| `analysis/step5b/` | LLM arms L0, L1, L2 and controls |
| `analysis/step6/` | baselines, exact instances, scalability |
| `analysis/step6b/` | fair baselines, harder exact instances, rate-model sensitivity |
| `analysis/step6c/` | two more repeats of the LLM arms, including all interrupted attempts |
| `analysis/step7/` | structured versus generic search (R-off, SA, O3 from O0) |
| `scripts/` | number macros and figures of the paper |
| `paper_inputs/` | `numbers.tex`, `numbers_extra.tex`, `refs.bib` and `supplement.tex` of the TMC version |

Each step folder holds its run scripts (`stepN_*.py`), its plan and summary, logs and the stored per-frame rows.
The `*_stats.py` scripts read only the stored rows, so every table can be rebuilt without re-running the methods.

Analysis plans and deviation logs were originally written in Persian and are provided here in English translation.

## Reproducing the tables

| table | run | statistics |
|---|---|---|
| main results (published frames and simulator) | `analysis/step6b/step6b_test.py authors`, `... sim` | `analysis/step6b/step6b_stats.py` |
| exact instances (MILP) | `analysis/step6b/step6b_b3.py` | `analysis/step6b/step6b_stats.py` |
| structured versus random search | `analysis/step7/step7_train.py`, `step7_test.py authors`, `... sim` | `analysis/step7/step7_stats.py` |
| LLM proposers and their repeats | `analysis/step5b/step5b_run.py`, `step5b_l0.py`, `analysis/step6c/step6c_run.py` | `step5b_stats.py`, `step6c_stats.py` |
| rounding in the reference pipeline | `analysis/step1_compare.py` | written by the same script (`step1_results.json`) |

The differences and intervals of the paper are collected in table files. `step5_stats.py` writes
`analysis/step5/paper_tables.md`; `step5b_stats.py`, `step6_stats.py` and `step6b_stats.py` each add their rows to the
previous file (`paper_tables_v2.md` to `paper_tables_v4.md`).
`analysis/step6c/paper_tables_v5.md` (v4 plus the step-6c rows) and `analysis/step7/paper_tables_v6.md` (v5 plus the
step-7 rows) were assembled from the outputs of `step6c_stats.py` and `step7_stats.py`. Then

```bash
python scripts/gen_numbers.py analysis/step6c/paper_tables_v5.md numbers.tex
```

gives `paper_inputs/numbers.tex` (identical apart from line endings). The absolute values of the main table are typed
into `gen_numbers.py` from `analysis/step6b/step6b_results.json`.

Values in `numbers_extra.tex` that are not produced by `gen_numbers.py` come from the summary outputs of the analysis
scripts in `analysis/`.

## Exploratory analyses added after the planned experiments

The scripts below were written after the planned (registered) experiments of steps 1 to 7. They use the stored rows,
the stored LLM responses and the same code paths; they run no new LLM call. Each writes its output next to itself with
the run date. Those that rebuild decisions check them against the stored rows and record the check in the output.

- `analysis/step6b/additional_checks.py` → `additional_checks.json`, from the stored rows only: success under the
  reference evaluation path with the stored fading realization ($E_\mathrm{auth}$) for every step-6b method and its
  difference to O0, M5O3@1s − B2′ (0.2) and M5O3@1s − B2′ (0.1) on the published frames and the simulator, L1 − C1 per
  LLM run and pooled with 95% and 90% intervals, and L1 − M3 and C1 − M3.
- `analysis/step6b/exploratory_checks_a.py` → `exploratory_checks_a.json` (needs `paper_code/`, about 15 minutes): the
  LLM allocations of the reference work's saved outputs and of our re-run (L0, run 1) completed with the reference LP
  and with the O chain, L1 replayed from its stored responses with and without the final O chain, the contribution of
  the search phase (L1, C1 and M3 minus O3), the share of frames below, equal to and above O0, O0 under the three
  evaluators and when decided on the stored fading, B2′ under E_erg and K20000, and decisions taken with link rates
  perturbed by up to ±10% and ±20%. The raw LLM responses are stored in the `*_calls.jsonl` files of `analysis/step5b`
  and `analysis/step6c/rep2`, `rep3`.
- `analysis/step6b/exploratory_checks_b.py` → `exploratory_checks_b.json` (needs `paper_code/` and the simulator
  episodes, about 80 minutes): the number K of fading draws in the decision evaluator (50 to 1000) for O3, B2′ (0.2)
  and M5O3@1s, the evaluation budget of C1 and M3 (5 to 40), completion times and the margin to the deadline under
  K20000 for the methods of the main table, the E_auth table, B2′ under the energy cap ε = 0 on the published frames
  and the simulator, and t intervals over seeds for the scalability runs together with B2′ (0.2) for N = 30, 50 and
  100. The decision times of the K part include the held-out scoring; `exploratory_checks_c.py` measures them without it.
- `analysis/step6b/exploratory_checks_c.py` → `exploratory_checks_c.json` (same requirements, about 70 minutes):
  success when the decision time is taken from the deadline, C1 and M3 with every candidate scored by the full O3
  chain (budget 30), results per load, frames below O0 under E_auth, the rate perturbation against O0 decided with
  the same perturbed rates, decision times per K without the held-out scoring, and completion-time bands of O0 and B1′.
- `analysis/step6b/exploratory_checks_d.py` → `exploratory_checks_d.json` (same requirements, about 70 minutes; the
  time-capped part runs with `--tcap`): Decision computed within the slot: deadline-aware decisions with a shortened
  deadline, including O3 with a time cap.
- `analysis/step6b/exploratory_checks_e.py` → `exploratory_checks_e.json` (same requirements, about 20 minutes):
  Boundary check of the within-slot comparison, LP with a 1.0-s delay bound, confidence intervals for the robustness
  checks, block-bootstrap p-values and vehicle-level comparison of the two evaluation paths.
- `analysis/step6b/mechanism_check.py` → `mechanism_check.json` (same requirements, about one hour): O3 and B2′ (0.2)
  run unchanged except for the function that scores candidates during the search, which is either the completion-time
  model of the reference LP with its fixed queue estimates, a model in which each server finishes all its work before
  returning any result (no order), or the exact FIFO evaluator. The decisions are scored with K20000 (and E_auth on the
  published frames) on the 100 published frames and the 10 simulator test seeds.

`--limit k` runs k frames per load (and k slots of one seed on the simulator) for a timing estimate.

## Reproducing the figures

Run from the repository root after `mkdir figures`:

```bash
python scripts/make_figs.py    # fig_anytime, fig_scalability
python scripts/make_figs2.py   # fig_pareto, fig_missred, fig_energy, fig_llm, fig_ratemodel, fig_structure
```

Both scripts use numbers typed in from the summaries and table files; the source is named next to each block.
The figures in `analysis/step5/figures`, `analysis/step6/figures` and `analysis/step6b/figures` are written by the
`*_stats.py` script of that step.

## Known limits

- The package was not re-run end to end.
- The simulator episodes (`analysis/step4/uavmec/data`, about 295 MB) are left out. Regenerate them with
  `python scripts/gen_episodes.py authors_like 2` inside `analysis/step4/uavmec`.
- `scripts/gen_numbers.py` says v4 in the header it writes, but `numbers.tex` is reproduced from v5. If a table row
  does not parse, it silently reuses the previous row's values.
- LLM answers are not reproducible (temperature 0.7, no seed).

## Changes to copies

- In run logs, absolute local paths were replaced (2 files): `analysis/step4/step4_b.log`, `analysis/step6c/step6c_run.log`.
- An OpenRouter key-management id inside saved error messages was redacted in the source logs before packaging.
- Not included: the virtual environment, API keys, the authors' repository, and `analysis/step6/authors_eval_copy.py`
  (see `get_authors_code.md`: it copies their glue code and their repository has no licence). Everything else runs
  without it; only `analysis/step6/step6_audit.py` needs it, and that audit's stored outputs are included.
