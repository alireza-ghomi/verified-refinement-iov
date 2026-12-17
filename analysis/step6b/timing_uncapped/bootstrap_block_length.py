"""Sensitivity of the bootstrap CI to the block length (1, 5, 10) on the published frames.

O3 - O0 and M5O3@1s - O0, success on K20000, from the stored rows only. The bootstrap is
step6b_stats.boot with the block length made a parameter; the seeds are those step6b_stats.py uses
(10 + index in METHODS[1:], so O3 -> 12 and M5O3@1s -> 17). Writes bootstrap_block_length_<run date and time>.json.
"""
import json
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
A = HERE.parents[1]
METHODS = ["O0", "O1", "O2", "O3", "B1'", "B2'", "B2'-0.2", "B2 (naive)", "M5O3@1s"]
ROWS = [json.loads(x) for x in open(A / "step6b" / "step6b_test_authors.jsonl", encoding="utf-8")]


def boot(keys, d, seed, block):
    rng = np.random.default_rng(seed)
    tot, cnt = np.zeros(10000), 0
    for L in sorted({k[0] for k in keys}):
        arr = np.array([x for k, x in sorted(zip(keys, d)) if k[0] == L])
        nb = int(np.ceil(len(arr) / block))
        st = rng.integers(0, len(arr), size=(10000, nb))
        for off in range(block):
            tot += arr[(st + off) % len(arr)].sum(1)
        cnt += nb * block
    return tot / cnt


def ser(m):
    return {(r["load"], r["frame"]): r["K20000"]["success_loaded"] for r in ROWS if r["method"] == m}


def main():
    s0 = ser("O0")
    out = {}
    for m in ("O3", "M5O3@1s"):
        seed = 10 + METHODS[1:].index(m)
        s = ser(m)
        keys = sorted(set(s) & set(s0))
        d = np.array([s[k] - s0[k] for k in keys]) * 100
        res = dict(n=len(keys), mean_pp=float(d.mean()), seed=seed)
        for b in (1, 5, 10):
            bm = boot(keys, d, seed, b)
            res[f"block_{b}"] = [float(np.percentile(bm, 2.5)), float(np.percentile(bm, 97.5))]
        out[f"{m} - O0"] = res
    json.dump(out, open(HERE / f"bootstrap_block_length_{time.strftime('%Y-%m-%d_%H%M')}.json", "w", encoding="utf-8"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
