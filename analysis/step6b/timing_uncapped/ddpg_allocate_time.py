"""Time of one DDPG allocation (step4_b.allocate) per slot, single process.

30 slots: test seeds 0-5 x loads 30-50, slot 0 of each episode. The first call also loads the actor
weights and is timed separately. The parts (features, actor forward pass, action_to_alloc) are timed
in a second pass on the same slots. Needs the episodes in step4/uavmec/data (see the README of the
repository for how to regenerate them). Writes ddpg_allocate_time_<run date and time>.json next to this file.
"""
import json
import pickle
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
A = HERE.parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(A / "step4"))
sys.path.insert(0, str(A / "step4" / "uavmec"))

import numpy as np  # noqa: E402

import step4_b as Bm  # noqa: E402
from uavmec import authors_like as AL  # noqa: E402
from uavmec.config import Config  # noqa: E402
from uavmec.ddpg import vehicle_features  # noqa: E402

DATA = A / "step4" / "uavmec" / "data"


def stats(v):
    v = np.array(v) * 1000
    return dict(median_ms=float(np.median(v)), p95_ms=float(np.percentile(v, 95)), max_ms=float(v.max()))


def main():
    slots = [pickle.load(open(DATA / f"al_ep_s{seed}_L{L}.pkl", "rb"))[0] for seed in range(6) for L in (30, 35, 40, 45, 50)]
    t0 = time.perf_counter()
    Bm.allocate(*slots[0])
    first = time.perf_counter() - t0
    total = []
    for raw0, stt in slots:
        t0 = time.perf_counter()
        Bm.allocate(raw0, stt)
        total.append(time.perf_counter() - t0)
    ag = Bm._agent["a"]
    parts = {"vehicle_features": [], "actor_forward": [], "action_to_alloc": []}
    for raw0, stt in slots:
        cfg = Config(spectrum="authors_like")
        t1 = time.perf_counter()
        feat = vehicle_features(stt, cfg)
        t2 = time.perf_counter()
        act = ag.act(feat)
        t3 = time.perf_counter()
        AL.action_to_alloc(act, raw0, cfg)
        t4 = time.perf_counter()
        parts["vehicle_features"].append(t2 - t1)
        parts["actor_forward"].append(t3 - t2)
        parts["action_to_alloc"].append(t4 - t3)
    out = dict(n=len(total), first_call_with_weight_loading_ms=first * 1000, allocate=stats(total),
               parts={k: stats(v) for k, v in parts.items()})
    json.dump(out, open(HERE / f"ddpg_allocate_time_{time.strftime('%Y-%m-%d_%H%M')}.json", "w", encoding="utf-8"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
