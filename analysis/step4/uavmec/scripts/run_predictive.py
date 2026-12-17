"""Compare the paper's myopic trajectories (data/ep_*) with predictive ones (data/epP_*)
end to end, and the lexicographic verifier, on identical mobility / tasks / channel draws."""
import os, sys, pickle, json, itertools
from multiprocessing import Pool
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from uavmec.config import Config
from uavmec.alloc import action_to_alloc, equal_alloc
from uavmec.evaluate import evaluate
from uavmec.ddpg import SharedDDPG, vehicle_features
from uavmec.refine import refine, HeuristicProposer

ROOT = os.path.join(os.path.dirname(__file__), "..")
_ag = {}


def job(args):
    mode, seed, load = args
    cfg = Config(spectrum=mode)
    if mode not in _ag:
        _ag[mode] = SharedDDPG(8, 4); _ag[mode].load(os.path.join(ROOT, "models", f"ddpg_{mode}.npz"))
    out = []
    for traj, prefix in (("myopic", "ep"), ("predictive", "epP")):
        eps = pickle.load(open(os.path.join(ROOT, "data", f"{prefix}_s{seed}_L{load}.pkl"), "rb"))
        for k, st in enumerate(eps):
            cov = float(st.D[st.assoc >= 0].sum() / st.D.sum())
            r = {"cov": cov}
            r["LoadProp"] = evaluate(equal_alloc(st, cfg), st, cfg)
            a_d = action_to_alloc(_ag[mode].act(vehicle_features(st, cfg)), st, cfg)
            ev_d = evaluate(a_d, st, cfg)
            r["DDPG"] = ev_d
            r["DDPG+greedy"] = refine(a_d, st, cfg, HeuristicProposer(), "greedy", ev0=ev_d)[1]
            if traj == "myopic":
                r["DDPG+greedy-lex"] = refine(a_d, st, cfg, HeuristicProposer(), "greedy", ev0=ev_d, order="lex")[1]
            out.append(dict(mode=mode, seed=seed, load=load, traj=traj, slot=k, cov=cov,
                            res={m: dict(J=float(v["J"]), succ=v["success"], fail=v["n_fail"])
                                 for m, v in r.items() if m != "cov"}))
    return out


if __name__ == "__main__":
    jobs = list(itertools.product(["orthogonal", "reuse"], range(10), [30, 40, 50]))
    rows = []
    with Pool(2) as p:
        for i, part in enumerate(p.imap_unordered(job, jobs)):
            rows += part
            print(i + 1, "/", len(jobs), flush=True)
    json.dump(rows, open(os.path.join(ROOT, "results", "predictive.json"), "w"))
