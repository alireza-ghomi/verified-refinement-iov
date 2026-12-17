"""Uncapped decision time of M5O3@1s on the published frames.

step6b_test.py stores time_s = min(elapsed, 1.0) for M5O3@1s. This script runs the same code path
(step6b_test.py, the M5O3@1s block: fresh frame, then step6_test.m5_cut with "o3") and keeps the true
elapsed time. 30 frames: frames 0, 3, 6, 9, 12 and 15 of each load. Single process.
Writes m5o3_uncapped_published_<run date and time>.jsonl and .json next to this file.
"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
A = HERE.parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(A / "step6b"))
sys.path.insert(0, str(A / "step6"))

import numpy as np  # noqa: E402

import step6b_common as b6  # noqa: E402
import step6_test as T6  # noqa: E402

c, s2, g4, k5 = b6.c, b6.s2, b6.g4, b6.k5
FRAMES = (0, 3, 6, 9, 12, 15)


def main():
    s2._block_network()
    stored = {(r["load"], r["frame"]): r["time_s"] for r in map(json.loads, open(A / "step6b" / "step6b_test_authors.jsonl", encoding="utf-8"))
              if r["method"] == "M5O3@1s"}
    rows = []
    for L in s2.LOADS:
        before = json.load(open(s2.COPY / f"simulation_data_cvx_drl_resource_{L}.json", encoding="utf-8"))
        for idx in FRAMES:
            t0 = time.perf_counter()
            f = k5.frame_of(L, idx, before[idx])
            f.t0 = t0
            s0, dec, held = s2.state_from_raw(before[idx]), c.ErgChannel(f, +1), c.ErgChannel(f, +1, g4.BIG_DRAWS)
            st, res = T6.m5_cut(f, s0, s2.evaluate(f, s0, dec), dec, held, "o3")
            elapsed = time.perf_counter() - f.t0
            rows.append(dict(load=L, frame=idx, time_s_uncapped=elapsed, time_s_stored=stored[(L, idx)]))
    t = np.array([r["time_s_uncapped"] for r in rows])
    summary = dict(n=len(t), median_s=float(np.median(t)), p95_s=float(np.percentile(t, 95)), max_s=float(t.max()),
                   max_overrun_ms=float(max(0.0, t.max() - 1.0) * 1000), frames_over_1s=int((t > 1.0).sum()),
                   frames=[list(FRAMES)], note="true elapsed time; step6b_test.py stores min(elapsed, 1.0)")
    stamp = time.strftime("%Y-%m-%d_%H%M")
    with open(HERE / f"m5o3_uncapped_published_{stamp}.jsonl", "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    json.dump(summary, open(HERE / f"m5o3_uncapped_published_{stamp}.json", "w", encoding="utf-8"), indent=1)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
