"""Headroom of collaborative computing on the SAME DDPG radio allocations."""
import os, sys, pickle, json, itertools
from multiprocessing import Pool
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from uavmec.config import Config
from uavmec.alloc import action_to_alloc
from uavmec.evaluate import evaluate
from uavmec.ddpg import SharedDDPG, vehicle_features
import uavmec.collab as C

ROOT = os.path.join(os.path.dirname(__file__), "..")
VARIANTS = [("base", None, False), ("A2A-link", "link", False), ("A2A-ideal", "ideal", False),
            ("V2V", None, True), ("A2A+V2V", "link", True)]


def job(args):
    mode, seed, load, v2v_range = args
    C.V2V_RANGE = v2v_range
    cfg = Config(spectrum=mode)
    ag = SharedDDPG(8, 4); ag.load(os.path.join(ROOT, "models", f"ddpg_{mode}.npz"))
    out = []
    for k, st in enumerate(pickle.load(open(os.path.join(ROOT, "data", f"ep_s{seed}_L{load}.pkl"), "rb"))):
        a = action_to_alloc(ag.act(vehicle_features(st, cfg)), st, cfg)
        res = {}
        for name, a2a, v2v in VARIANTS:
            r = C.evaluate_collab(a, st, cfg, a2a=a2a, v2v=v2v)
            res[name] = {k2: r[k2] for k2 in ("J", "success", "fwd_share", "v2v_share")}
        out.append(dict(mode=mode, seed=seed, load=load, range=v2v_range, slot=k, res=res))
    return out


if __name__ == "__main__":
    jobs = list(itertools.product(["orthogonal", "reuse"], range(10), [30, 40, 45, 50], [100.0]))
    jobs += list(itertools.product(["orthogonal"], range(10), [45], [50.0]))
    rows = []
    with Pool(2) as p:
        for i, part in enumerate(p.imap_unordered(job, jobs)):
            rows += part
            if (i + 1) % 10 == 0:
                print(i + 1, "/", len(jobs), flush=True)
    json.dump(rows, open(os.path.join(ROOT, "results", "collab.json"), "w"))
    print("done", flush=True)
