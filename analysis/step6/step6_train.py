"""Step 6: choose the O3+ variant and the DPP parameter V on the training seeds 100-107 (authors_like), single process.
Writes step6_train_rows.jsonl and step6_choice.json (the frozen choices)."""
import json
import pickle
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "step4"))
sys.path.insert(0, str(HERE.parent / "step4" / "uavmec"))

import numpy as np  # noqa: E402

import step6_common as k6  # noqa: E402
import step4_b as Bm  # noqa: E402  (DDPG allocation; its LP patches are the same warm-LP-with-fallback as step 5)

c, s2, g4, k5 = k6.c, k6.s2, k6.g4, k6.k5
VS = (0.1, 1.0, 10.0, 100.0)
DATA = HERE.parent / "step4" / "uavmec" / "data"


def slots(seeds):
    for seed in seeds:
        for L in s2.LOADS:
            for slot, (raw0, stt) in enumerate(pickle.load(open(DATA / f"al_ep_s{seed}_L{L}.pkl", "rb"))):
                yield seed, L, slot, Bm.allocate(raw0, stt)


def main():
    s2._block_network()
    out = open(HERE / "step6_train_rows.jsonl", "w", encoding="utf-8")
    queues = {}
    for seed, L, slot, raw in slots(range(100, 108)):
        idx = 1000 * seed + slot
        rows = []
        t0 = time.perf_counter()
        f = k5.frame_of(L, idx, raw)
        st = s2.state_from_raw(raw)
        dec = c.ErgChannel(f, +1)
        start = k6.o_start(f, st, dec)
        t_start = time.perf_counter() - t0
        for var in ("O3",) + k6.VARIANTS:
            t = time.perf_counter()
            res = k6.o3plus(f, st, dec, var, np.random.default_rng([seed, L, slot, 1]), start=start)
            rows.append(dict(method=var, time_s=time.perf_counter() - t + t_start, **g4.metrics(res)))
        for V in VS:
            key = (seed, L, V)
            if slot == 0 or key not in queues:
                queues[key] = k6.initial_queues(f)
            t = time.perf_counter()
            res, qb, qu = k6.dpp_slot(f, st, dec, V, *queues[key])
            queues[key] = (qb, qu)
            rows.append(dict(method=f"B1_V{V}", time_s=time.perf_counter() - t, **g4.metrics(res)))
        for r in rows:
            out.write(json.dumps(dict(seed=seed, load=L, slot=slot, **r)) + "\n")
        out.flush()
        if slot == 19:
            print(seed, L, flush=True)
    rows = [json.loads(x) for x in open(HERE / "step6_train_rows.jsonl", encoding="utf-8")]
    summ = {}
    for m in sorted({r["method"] for r in rows}):
        rs = [r for r in rows if r["method"] == m]
        t = np.array([r["time_s"] for r in rs])
        summ[m] = dict(success=float(np.mean([r["success_loaded"] for r in rs]) * 100), J=float(np.mean([r["J"] for r in rs])),
                       time_median=float(np.median(t)), time_p95=float(np.percentile(t, 95)))
    ok = [v for v in k6.VARIANTS if summ[v]["time_p95"] <= 1.0]
    top = max(summ[v]["success"] for v in ok)
    variant = min((v for v in ok if summ[v]["success"] >= top - 0.05), key=lambda v: summ[v]["J"])
    topv = max(summ[f"B1_V{V}"]["success"] for V in VS)
    V = min((V for V in VS if summ[f"B1_V{V}"]["success"] >= topv - 0.05), key=lambda V: summ[f"B1_V{V}"]["J"])
    json.dump(dict(variant=variant, V=V, summary=summ, rule="O3+: best mean success (E_erg) with p95 <= 1 s, ties (< 0.05 pp) -> lower J; "
                   "V: best mean success, ties -> lower J"), open(HERE / "step6_choice.json", "w"), indent=1)
    print(json.dumps(dict(variant=variant, V=V, summary=summ), indent=1))


if __name__ == "__main__":
    main()
