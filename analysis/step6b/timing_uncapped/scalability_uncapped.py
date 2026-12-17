"""Uncapped decision time of M5O3@1s and M5O3+@1s in the scalability configurations (step 6 Part C).

step6_test.py stores min(elapsed, 1.0) for these two methods. This script builds the slots exactly as
step6_c.py does (heuristic start), calls step6_test.m5_cut for each method and keeps the true elapsed
time. One seed (200) x 20 slots x all 12 (N, U) configurations. Single process.
Writes scalability_uncapped_<run date and time>.json next to this file.
"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
A = HERE.parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(A / "step6"))
sys.path.insert(0, str(A / "step4"))
sys.path.insert(0, str(A / "step4" / "uavmec"))

import numpy as np  # noqa: E402

import step6_c as SC  # noqa: E402
import step6_test as T  # noqa: E402

c, s2, g4, k5 = T.c, T.s2, T.g4, T.k5
SEED, SLOTS = 200, 20


def run_slot(L, idx, raw):
    out = {}
    for name, solver in (("M5O3@1s", "o3"), ("M5O3+@1s", "o3plus")):
        t0 = time.perf_counter()
        f = k5.frame_of(L, idx, raw)
        f.t0 = t0
        s0, dec, held = s2.state_from_raw(raw), c.ErgChannel(f, +1), c.ErgChannel(f, +1, g4.BIG_DRAWS)
        T.m5_cut(f, s0, s2.evaluate(f, s0, dec), dec, held, solver)
        out[name] = time.perf_counter() - f.t0
    return out


def main():
    s2._block_network()
    res = []
    for N, U in SC.CONFIGS:
        cfg, scale = SC.config(N, U)
        ep = SC.ScaledEpisode(cfg, SEED, round(0.8 * N, 1), scale)
        t = {"M5O3@1s": [], "M5O3+@1s": []}
        for slot in range(SLOTS):
            raw0, _ = ep.frame()
            raw = SC.pad(SC.heuristic_alloc(raw0), U)
            for k, v in run_slot(40, 1000 * SEED + slot, raw).items():
                t[k].append(v)
        row = dict(N=N, U=U, slots=SLOTS)
        for k, v in t.items():
            v = np.array(v)
            row[k] = dict(max_s=float(v.max()), median_s=float(np.median(v)), slots_over_1s=int((v > 1.0).sum()))
        res.append(row)
        print(json.dumps(row), flush=True)
    json.dump(dict(seed=SEED, note="true elapsed time; step6_test.py stores min(elapsed, 1.0)", rows=res),
              open(HERE / f"scalability_uncapped_{time.strftime('%Y-%m-%d_%H%M')}.json", "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()
