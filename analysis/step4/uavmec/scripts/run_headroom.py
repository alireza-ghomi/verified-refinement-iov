"""How much can single-edit refinement gain at most?  Verified greedy search driven by a
large budget of random (eps=1) and rule-based + random proposals, versus the rule-based
proposer at the default budget.  An empirical ceiling for any proposer (incl. an LLM) that
uses the same edit actions."""
import os, sys, pickle, json, itertools
from multiprocessing import Pool
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from uavmec.config import Config
from uavmec.alloc import action_to_alloc
from uavmec.evaluate import evaluate
from uavmec.ddpg import SharedDDPG, vehicle_features
from uavmec.refine import refine, HeuristicProposer, NoisyProposer

ROOT = os.path.join(os.path.dirname(__file__), "..")


class Mixed:
    """Rule-based candidates followed by many random ones (exploration)."""
    name = "mixed"

    def __init__(self, n_rand, seed):
        self.h = HeuristicProposer(k=24)
        self.r = NoisyProposer(HeuristicProposer(k=n_rand), 1.0, seed)
        self.n_rand = n_rand

    def propose(self, a, ev, st, cfg, history=()):
        out = self.h.propose(a, ev, st, cfg, history)
        rr = self.r
        out += [rr._random_action(st, cfg) for _ in range(self.n_rand)]
        return out


def job(args):
    mode, seed, load = args
    cfg = Config(spectrum=mode)
    ag = SharedDDPG(8, 4); ag.load(os.path.join(ROOT, "models", f"ddpg_{mode}.npz"))
    eps = pickle.load(open(os.path.join(ROOT, "data", f"ep_s{seed}_L{load}.pkl"), "rb"))
    out = []
    for k, st in enumerate(eps):
        a_d = action_to_alloc(ag.act(vehicle_features(st, cfg)), st, cfg)
        ev_d = evaluate(a_d, st, cfg)
        r = {"DDPG": ev_d}
        r["rule-60"] = refine(a_d, st, cfg, HeuristicProposer(), "greedy", ev0=ev_d)[1]
        r["search-400"] = refine(a_d, st, cfg, Mixed(60, 1000 * seed + k), "greedy", rounds=12,
                                 budget=400, ev0=ev_d)[1]
        out.append(dict(mode=mode, seed=seed, load=load, slot=k,
                        res={m: dict(J=float(v["J"]), succ=v["success"]) for m, v in r.items()}))
    return out


if __name__ == "__main__":
    jobs = list(itertools.product(["orthogonal", "reuse"], [0, 1, 2], [45, 50]))
    rows = []
    with Pool(2) as p:
        for i, part in enumerate(p.imap_unordered(job, jobs)):
            rows += part
            print(i + 1, "/", len(jobs), flush=True)
    json.dump(rows, open(os.path.join(ROOT, "results", "headroom.json"), "w"))
