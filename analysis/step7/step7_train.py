"""Step 7 tuning: choose the SA temperature schedule on the training seeds only (plan: step7_plan.md, section 2).

Writes step7_choice.json. No test seed and no published frame is read here.
"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "step6"))

import numpy as np  # noqa: E402

import step7_common as k7  # noqa: E402
import step6_train as T  # noqa: E402

c, s2, g4, k5 = k7.c, k7.s2, k7.g4, k7.k5
GRID = [(t0, r) for t0 in (0.03, 0.1, 0.3, 1.0, 3.0) for r in (0.1, 0.01)]
TRAIN_SEEDS = range(100, 108)


def main():
    s2._block_network()
    acc = {g: dict(succ=0.0, J=0.0, n=0) for g in GRID}
    base = dict(succ=0.0, J=0.0, n=0)
    log = open(HERE / "step7_train_rows.jsonl", "w", encoding="utf-8")
    t0 = time.perf_counter()
    for n, (seed, L, slot, raw) in enumerate(T.slots(TRAIN_SEEDS), 1):
        idx = 1000 * seed + slot
        f = k5.frame_of(L, idx, raw)
        st = s2.state_from_raw(raw)
        dec = c.ErgChannel(f, +1)
        start = k7.start_o0(f, st, dec)
        base["succ"] += start["success_loaded"]
        base["J"] += start["J"]
        base["n"] += 1
        row = dict(seed=seed, load=L, slot=slot, O0=[start["success_loaded"], start["J"]])
        for g in GRID:
            r = k7.anneal(f, st, start, np.random.default_rng([seed, L, slot, 7]), *g)
            acc[g]["succ"] += r["success_loaded"]
            acc[g]["J"] += r["J"]
            acc[g]["n"] += 1
            row[f"SA_{g[0]}_{g[1]}"] = [r["success_loaded"], r["J"]]
        log.write(json.dumps(row, default=s2.default) + "\n")
        if n % 100 == 0:
            log.flush()
            print(n, f"{time.perf_counter() - t0:.0f}s", flush=True)
    rows = [dict(t0=g[0], ratio=g[1], succ=100 * a["succ"] / a["n"], J=a["J"] / a["n"], n=a["n"]) for g, a in acc.items()]
    rows.sort(key=lambda x: (-x["succ"], x["J"], x["t0"]))
    for r in rows:
        print(f"  SA t0={r['t0']:<5} ratio={r['ratio']:<5} succ {r['succ']:.3f} J {r['J']:.4f}")
    best = rows[0]
    out = dict(sa_t0=best["t0"], sa_ratio=best["ratio"], train_seeds=list(TRAIN_SEEDS), slots=best["n"],
               O0_succ=100 * base["succ"] / base["n"], O0_J=base["J"] / base["n"], grid=rows,
               rule="highest training success on E_erg, then lower J, then smaller t0")
    json.dump(out, open(HERE / "step7_choice.json", "w", encoding="utf-8"), indent=1, default=float)
    print("chosen", best["t0"], best["ratio"], f"({time.perf_counter() - t0:.0f}s)")


if __name__ == "__main__":
    main()
