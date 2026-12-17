"""Experiments.
  E1 main   : load sweep x spectrum mode x methods            (10 seeds x 20 slots)
  E2 noise  : proposer error rate eps, unverified vs verified  (load 45)
  E3 budget : evaluation budget of the greedy verifier         (load 45)
Every method sees exactly the same pre-generated slot states."""
import os, sys, glob, pickle, json, time, itertools
from multiprocessing import Pool
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from uavmec.config import Config
from uavmec.alloc import action_to_alloc, equal_alloc
from uavmec.evaluate import evaluate
from uavmec.ddpg import SharedDDPG, vehicle_features
from uavmec.refine import refine, HeuristicProposer, NoisyProposer

ROOT = os.path.join(os.path.dirname(__file__), "..")
SEEDS = list(range(10))
LOADS = [30, 35, 40, 45, 50]
_agents = {}


def agent(mode):
    if mode not in _agents:
        ag = SharedDDPG(8, 4)
        ag.load(os.path.join(ROOT, "models", f"ddpg_{mode}.npz"))
        _agents[mode] = ag
    return _agents[mode]


def episodes(seed, load):
    return pickle.load(open(os.path.join(ROOT, "data", f"ep_s{seed}_L{load}.pkl"), "rb"))


def rec(ev, info=None, t_base=0.0):
    d = dict(J=float(ev["J"]), succ=ev["success"], fail=ev["n_fail"], delay=ev["mean_delay"],
             E=float(ev["E"]), n_act=len(ev["act"]))
    if info:
        d.update(J0=float(info["J0"]), n_eval=info["n_eval"], n_calls=info["n_calls"],
                 acc=info["accepted"], t=info["t"] + t_base)
    return d


def base_allocs(st, cfg):
    t = time.time()
    a_d = action_to_alloc(agent(cfg.spectrum).act(vehicle_features(st, cfg)), st, cfg)
    ev_d = evaluate(a_d, st, cfg)
    t_d = time.time() - t
    return a_d, ev_d, t_d


def job_main(args):
    mode, seed, load = args
    cfg = Config(spectrum=mode)
    H = HeuristicProposer()
    out = []
    for k, st in enumerate(episodes(seed, load)):
        r = {}
        a_e = equal_alloc(st, cfg); ev_e = evaluate(a_e, st, cfg)
        r["LoadProp"] = rec(ev_e)
        a_d, ev_d, t_d = base_allocs(st, cfg)
        r["DDPG"] = rec(ev_d, dict(J0=ev_d["J"], n_eval=0, n_calls=0, accepted=0, t=0), t_d)
        for sch in ("unverified", "batch", "greedy"):
            _, ev, info = refine(a_d, st, cfg, H, sch, ev0=ev_d)
            r[f"DDPG+H-{sch}"] = rec(ev, info, t_d)
        _, ev, info = refine(a_e, st, cfg, H, "greedy", ev0=ev_e)
        r["LoadProp+H-greedy"] = rec(ev, info)
        out.append(dict(mode=mode, seed=seed, load=load, slot=k, res=r))
    return out


def job_noise(args):
    mode, seed, eps = args
    cfg, load = Config(spectrum=mode), 45
    out = []
    for k, st in enumerate(episodes(seed, load)):
        a_d, ev_d, t_d = base_allocs(st, cfg)
        r = {"DDPG": rec(ev_d)}
        for sch in ("unverified", "batch", "greedy"):
            P = NoisyProposer(HeuristicProposer(), eps, seed=1000 * seed + k)
            _, ev, info = refine(a_d, st, cfg, P, sch, ev0=ev_d)
            r[sch] = rec(ev, info)
        out.append(dict(mode=mode, seed=seed, eps=eps, slot=k, res=r))
    return out


def job_budget(args):
    mode, seed, budget = args
    cfg, load = Config(spectrum=mode), 45
    out = []
    for k, st in enumerate(episodes(seed, load)):
        a_d, ev_d, _ = base_allocs(st, cfg)
        _, ev, info = refine(a_d, st, cfg, HeuristicProposer(), "greedy", rounds=50, budget=budget, ev0=ev_d)
        out.append(dict(mode=mode, seed=seed, budget=budget, slot=k,
                        res={"DDPG": rec(ev_d), "greedy": rec(ev, info)}))
    return out


def run(name, fn, jobs):
    path = os.path.join(ROOT, "results", f"{name}.json")
    t = time.time()
    rows = []
    with Pool(2) as p:
        for i, part in enumerate(p.imap_unordered(fn, jobs)):
            rows += part
            if (i + 1) % 10 == 0:
                print(name, f"{i + 1}/{len(jobs)} jobs, {time.time() - t:.0f}s", flush=True)
    json.dump(rows, open(path, "w"))
    print(name, "done", len(rows), "rows", f"{time.time() - t:.0f}s", flush=True)


if __name__ == "__main__":
    os.makedirs(os.path.join(ROOT, "results"), exist_ok=True)
    which = sys.argv[1:] or ["main", "noise", "budget"]
    modes = ["orthogonal", "reuse"]
    if "main" in which:
        run("main", job_main, list(itertools.product(modes, SEEDS, LOADS)))
    if "noise" in which:
        run("noise", job_noise, list(itertools.product(modes, SEEDS, [0.0, 0.25, 0.5, 0.75, 1.0])))
    if "budget" in which:
        run("budget", job_budget, list(itertools.product(modes, SEEDS[:5], [5, 10, 20, 40, 80, 160])))
