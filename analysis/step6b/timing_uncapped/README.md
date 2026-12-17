# Uncapped timing and bootstrap block length

Measurements behind four numbers of the supplementary material that are not in the stored rows of the earlier steps.
All runs: 29 November 2026, Intel Core i7-4702MQ, single process, nothing else running. Each output file name carries its
run date and time.

| script | what it measures | output |
|---|---|---|
| `m5o3_uncapped_published.py` | true decision time of M5O3@1s on 30 published frames (frames 0, 3, 6, 9, 12, 15 of each load); `step6b_test.py` stores `min(elapsed, 1.0)` | `m5o3_uncapped_published_2026-11-29_2225.json`, `.jsonl` |
| `scalability_uncapped.py` | true decision time of M5O3@1s and M5O3+@1s in the 12 scalability configurations (seed 200, 20 slots, heuristic start); `step6_test.py` stores `min(elapsed, 1.0)` | `scalability_uncapped_2026-11-29_2230.json` |
| `ddpg_allocate_time.py` | time of one DDPG allocation (`step4_b.allocate`) on 30 simulator slots, and of its parts | `ddpg_allocate_time_2026-11-29_2224.json`, `ddpg_allocate_time_2026-11-29_2231.json` (two runs) |
| `bootstrap_block_length.py` | 95% CI of O3 − O0 and M5O3@1s − O0 with block lengths 1, 5 and 10, from `step6b_test_authors.jsonl` | `bootstrap_block_length_2026-11-29_2224.json` |

Run each script from any folder with the repository's Python environment; paths are relative to `analysis/`. The first three
need the authors' code (`get_authors_code.md`); `ddpg_allocate_time.py` also needs the simulator episodes in
`analysis/step4/uavmec/data` (see the main README).

The first measurement of the uncapped M5O3@1s time on the published frames, from which the numbers in the supplementary
material were taken, was not kept; the files here are a re-run. Times vary between runs on the same machine, so the re-run
differs slightly from the printed values.
