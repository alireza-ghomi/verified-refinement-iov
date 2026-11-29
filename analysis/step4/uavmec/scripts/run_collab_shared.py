"""Collaborative computing with SHARED spectrum: k_v RBs (V2V sidelink) and k_a RBs (A2A
forwarding) are carved out of the same 55-RB band; the DDPG scheduler allocates only the
remaining RBs to V2I/G2A links.  V2V pairs split their k_v RBs equally; each UAV gets
k_a / U RBs for forwarding.  Baseline = paper's model with all 55 RBs."""
import os, sys, pickle, json, itertools
from multiprocessing import Pool
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from uavmec.config import Config
from uavmec.alloc import action_to_alloc
from uavmec.ddpg import SharedDDPG, vehicle_features
import uavmec.collab as C

ROOT = os.path.join(os.path.dirname(__file__), "..")
RB = 180e3
CONFIGS = [("base", 0, 0), ("V2V k2", 2, 0), ("V2V k4", 4, 0), ("V2V k6", 6, 0),
           ("A2A k5", 0, 5), ("A2A k10", 0, 10), ("both k4+5", 4, 5), ("both k4+10", 4, 10)]


def job(args):
    mode, seed, load = args
    ag = SharedDDPG(8, 4); ag.load(os.path.join(ROOT, "models", f"ddpg_{mode}.npz"))
    out = []
    for k, st in enumerate(pickle.load(open(os.path.join(ROOT, "data", f"ep_s{seed}_L{load}.pkl"), "rb"))):
        res = {}
        for name, kv, ka in CONFIGS:
            cfg = Config(spectrum=mode, B_total=(55 - kv - ka) * RB + 1.0)
            a = action_to_alloc(ag.act(vehicle_features(st, cfg)), st, cfg)
            n_pairs = max(1, int((C.v2v_helpers(st, cfg)[0] >= 0).sum())) if kv else 1
            C.V2V_BW = kv * RB / n_pairs
            C.A2A_BW = max(ka, 1e-9) * RB / st.gU.shape[1]
            r = C.evaluate_collab(a, st, cfg, a2a="link" if ka else None, v2v=bool(kv))
            res[name] = dict(J=r["J"], success=r["success"])
        out.append(dict(mode=mode, seed=seed, load=load, slot=k, res=res))
    return out


if __name__ == "__main__":
    jobs = list(itertools.product(["orthogonal", "reuse"], range(10), [40, 45, 50]))
    rows = []
    with Pool(2) as p:
        for i, part in enumerate(p.imap_unordered(job, jobs)):
            rows += part
            if (i + 1) % 10 == 0:
                print(i + 1, "/", len(jobs), flush=True)
    json.dump(rows, open(os.path.join(ROOT, "results", "collab_shared.json"), "w"))
    print("done", flush=True)
