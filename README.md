# Verification, not intelligence: exact queue-aware evaluation for LLM-assisted resource allocation in multi-UAV vehicular networks

Code, analysis plans and stored results for the paper. The analysis re-examines the pipeline of
Ji et al. (arXiv:2605.04436) in steps 1 to 7.

## Requirements

Everything here needs Python 3.11 and the packages from `pip install -r requirements.txt`, plus the authors' code in
`paper_code/` (see `get_authors_code.md`). Steps 5b and 6c also call an LLM API; they read `LLM_API_KEY`,
`LLM_BASE_URL`, `LLM_MODEL` and `LLM_PROVIDER` from the environment. No other step uses the network.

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
| `paper_inputs/` | `numbers.tex` and `numbers_extra.tex` of the paper; `refs.bib` and `supplement.tex` of the TMC version |

Each step folder holds its run scripts (`stepN_*.py`), its plan and summary, logs and the stored per-frame rows.
All `*_stats.py` scripts read only the stored rows, so every table can be rebuilt without re-running the methods.
Analysis plans and deviation logs started out in Persian; we provide English translations here.

## Reproducing the tables

| table | run | statistics |
|---|---|---|
| main results (published frames and simulator) | `analysis/step6b/step6b_test.py authors`, `... sim` | `analysis/step6b/step6b_stats.py` |
| exact instances (MILP) | `analysis/step6b/step6b_b3.py` | `analysis/step6b/step6b_stats.py` |
| structured versus random search | `analysis/step7/step7_train.py`, `step7_test.py authors`, `... sim` | `analysis/step7/step7_stats.py` |
| LLM proposers and their repeats | `analysis/step5b/step5b_run.py`, `step5b_l0.py`, `analysis/step6c/step6c_run.py` | `step5b_stats.py`, `step6c_stats.py` |
| rounding in the reference pipeline | `analysis/step1_compare.py` | written by the same script (`step1_results.json`) |

Differences and intervals for the paper live in table files. Running `step5_stats.py` writes
`analysis/step5/paper_tables.md`; `step5b_stats.py`, `step6_stats.py` and `step6b_stats.py` each add their rows to the
previous file (`paper_tables_v2.md` to `paper_tables_v4.md`). We assembled the later tables from the outputs of
`step6c_stats.py` and `step7_stats.py`: `analysis/step6c/paper_tables_v5.md` is v4 plus the step-6c rows, and
`analysis/step7/paper_tables_v6.md` is v5 plus the step-7 rows. From the v5 table,

```bash
python scripts/gen_numbers.py analysis/step6c/paper_tables_v5.md numbers.tex
```

gives `paper_inputs/numbers.tex` (identical apart from line endings). `gen_numbers.py` holds the absolute values of
the main table, typed in from `analysis/step6b/step6b_results.json`. Values in `numbers_extra.tex` that are not
produced by `gen_numbers.py` come from the summary outputs of the analysis scripts in `analysis/`.

## Exploratory analyses added after the planned experiments

We wrote everything in this section after the planned (registered) experiments of steps 1 to 7. These scripts use
the stored rows, the stored LLM responses and the same code paths, and none of them runs a new LLM call. Each writes
its output next to itself with the run date. Those that rebuild decisions check them against the stored rows and
record the check in the output.

Two of the scripts rely only on material already stored in the repository. The first,
`analysis/step6b/additional_checks.py` (`additional_checks.json`, stored rows only), computes success under the
reference evaluation path with the stored fading realization ($E_\mathrm{auth}$) for every step-6b method and its
difference to O0. That script also gives M5O3@1s − B2′ (0.2) and M5O3@1s − B2′ (0.1) on the published frames and the
simulator, L1 − C1 per LLM run and pooled with 95% and 90% intervals, plus L1 − M3 and C1 − M3.

`analysis/step6b/exploratory_checks_a.py` (`exploratory_checks_a.json`, needs `paper_code/`, about 15 minutes) starts
from the LLM allocations of the reference work's saved outputs and of our re-run (L0, run 1), completed with the
reference LP and with the O chain. It replays L1 from its stored responses with and without the final O chain and
reports the contribution of the search phase (L1, C1 and M3 minus O3). Its output also covers the share of frames
below, equal to and above O0, and O0 under the three evaluators and when decided on the stored fading. B2′ under
E_erg and K20000, and decisions taken with link rates perturbed by up to ±10% and ±20%, appear in the same output.
Raw LLM responses it reads sit in the `*_calls.jsonl` files of `analysis/step5b` and `analysis/step6c/rep2`, `rep3`.

The remaining scripts need `paper_code/` and the simulator episodes. `analysis/step6b/exploratory_checks_b.py`
(`exploratory_checks_b.json`, about 80 minutes) varies the number K of fading draws in the decision evaluator (50 to
1000) for O3, B2′ (0.2) and M5O3@1s, and the evaluation budget of C1 and M3 (5 to 40). Beyond those sweeps, the run
collects completion times and the margin to the deadline under K20000 for the methods of the main table, the E_auth
table, B2′ under the energy cap ε = 0 on the published frames and the simulator. From the same run come t intervals
over seeds for the scalability runs, together with B2′ (0.2) for N = 30, 50 and 100. Decision times reported for the
K part include the held-out scoring; `exploratory_checks_c.py` measures them without it.

`analysis/step6b/exploratory_checks_c.py` (`exploratory_checks_c.json`, about 70 minutes, same requirements) covers
success when the decision time is taken from the deadline. It reports C1 and M3 with every candidate scored by the
full O3 chain (budget 30), results per load, and frames below O0 under E_auth. Next, the script checks the rate
perturbation against O0 decided with the same perturbed rates, and decision times per K without the held-out scoring.
The script also records completion-time bands of O0 and B1′.

`analysis/step6b/exploratory_checks_d.py` (`exploratory_checks_d.json`, same requirements, about 70 minutes; the
time-capped part runs with `--tcap`) handles decisions computed within the slot: deadline-aware decisions with a
shortened deadline, including O3 with a time cap. Next comes `analysis/step6b/exploratory_checks_e.py`
(`exploratory_checks_e.json`, about 20 minutes, again with the same requirements), which runs the boundary check of
the within-slot comparison and an LP with a 1.0-s delay bound. This script also provides confidence intervals for
the robustness checks, block-bootstrap p-values and a vehicle-level comparison of the two evaluation paths.

`analysis/step6b/mechanism_check.py` (`mechanism_check.json`, about one hour, same requirements) runs O3 and B2′
(0.2) unchanged except for the function that scores candidates during the search. That scoring function uses one of
three options: the completion-time model of the reference LP with its fixed queue estimates, a model in which each
server finishes all its work before returning any result (no order), or the exact FIFO evaluator. Decisions are
scored with K20000 (and E_auth on the published frames) on the 100 published frames and the 10 simulator test seeds.

For a timing estimate, pass `--limit k`; it runs k frames per load (and k slots of one seed on the simulator).

## Reproducing the figures

Run from the repository root after `mkdir figures`:

```bash
python scripts/make_figs.py    # fig_anytime, fig_scalability
python scripts/make_figs2.py   # fig_pareto, fig_missred, fig_energy, fig_llm, fig_ratemodel, fig_structure
```

We typed the numbers in both scripts from the summaries and table files, and each block names its source. Each
step's `*_stats.py` script writes the figures in `analysis/step5/figures`, `analysis/step6/figures` and
`analysis/step6b/figures`.

## Known limits

The package was not re-run end to end. The simulator episodes (`analysis/step4/uavmec/data`, about 295 MB) are left
out; regenerate them with `python scripts/gen_episodes.py authors_like 2` inside `analysis/step4/uavmec`.
`scripts/gen_numbers.py` writes `paper_inputs/numbers.tex` from `analysis/step6c/paper_tables_v5.md`, and a table row
it cannot parse stops the script with an error naming the source file, line and macro. LLM answers are not
reproducible (temperature 0.7, no seed).

## Changes to copies

A few edits were made before packaging. We replaced absolute local paths in two run logs,
`analysis/step4/step4_b.log` and `analysis/step6c/step6c_run.log`, and redacted an OpenRouter key-management id inside
saved error messages in the source logs. The package leaves out the virtual environment, API keys, the authors'
repository, and `analysis/step6/authors_eval_copy.py` (see `get_authors_code.md`: it copies their glue code and their
repository has no licence). Everything else runs without it; only `analysis/step6/step6_audit.py` needs it, and the
repository includes that audit's stored outputs.
